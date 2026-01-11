"""
AWS Lambda Handler for Webscraper + MongoDB Pipeline

Endpoints:
- GET /scrape?ticker=SYMBOL - Scrapes Screener.in and upserts data to MongoDB
- GET /health - Health check

Deploy as container image to AWS Lambda.
Uses Playwright for efficient browser automation.
"""

import os
import json
import traceback
from pathlib import Path

# Set Lambda-specific paths before importing WebScraper
os.environ["LAMBDA_SCRAPER"] = "1"

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from mangum import Mangum

# Import scraping and pipeline modules
from WebScraper import scrape_screener_company
from DataPipeline_MongoDB import process_company_data

# ═══════════════════════════════════════════════════════════════════════════════
# FASTAPI APP
# ═══════════════════════════════════════════════════════════════════════════════

app = FastAPI(
    title="Finance Scraper Lambda",
    description="Webscraper for Screener.in with MongoDB pipeline",
    version="1.0.0",
)


@app.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "name": "Finance Scraper Lambda",
        "version": "1.0.0",
        "endpoints": {
            "/scrape": "GET /scrape?ticker=SYMBOL - Scrape and upload to MongoDB",
            "/health": "Health check"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "chrome": os.environ.get("CHROME_BIN", "not set")}


@app.get("/scrape")
async def scrape_ticker(ticker: str = Query(..., description="Stock ticker symbol (e.g., RELIANCE, TCS)")):
    """
    Scrape financial data for a ticker from Screener.in and upsert to MongoDB.
    
    Flow:
    1. WebScraper downloads CSVs (Balance_Sheet, Profit_Loss, Cash_Flows) to /tmp
    2. DataPipeline_MongoDB reads CSVs and upserts to MongoDB Atlas
    3. Returns summary of what was processed
    """
    ticker = ticker.upper().strip()
    
    if not ticker:
        raise HTTPException(status_code=400, detail="Ticker symbol is required")
    
    result = {
        "ticker": ticker,
        "scrape_status": None,
        "pipeline_status": None,
        "files_created": [],
        "errors": []
    }
    
    try:
        # Step 1: Scrape data from Screener.in
        print(f"🔍 Starting scrape for: {ticker}")
        
        company_folder, tables_saved = scrape_screener_company(ticker)
        
        result["scrape_status"] = "success"
        result["files_created"] = list(tables_saved.keys()) if tables_saved else []
        result["scrape_folder"] = str(company_folder)
        
        print(f"✅ Scrape complete: {len(tables_saved)} tables saved")
        
    except Exception as e:
        result["scrape_status"] = "failed"
        result["errors"].append(f"Scrape error: {str(e)}")
        print(f"❌ Scrape failed: {e}")
        traceback.print_exc()
        # Return early if scraping failed
        return JSONResponse(status_code=500, content=result)
    
    try:
        # Step 2: Run MongoDB pipeline
        print(f"📤 Running MongoDB pipeline for: {ticker}")
        
        # Use /tmp for Lambda (where WebScraper saves data)
        if os.environ.get("LAMBDA_SCRAPER"):
            base_dir = "/tmp/webscraped_Data"
        else:
            base_dir = str(Path(__file__).parent / "webscraped_Data")
        
        process_company_data(ticker, base_dir)
        
        result["pipeline_status"] = "success"
        print(f"✅ MongoDB pipeline complete")
        
    except Exception as e:
        result["pipeline_status"] = "failed"
        result["errors"].append(f"Pipeline error: {str(e)}")
        print(f"❌ Pipeline failed: {e}")
        traceback.print_exc()
    
    # Return appropriate status code
    if result["scrape_status"] == "success" and result["pipeline_status"] == "success":
        return JSONResponse(status_code=200, content=result)
    else:
        return JSONResponse(status_code=500, content=result)


# ═══════════════════════════════════════════════════════════════════════════════
# LAMBDA HANDLER
# ═══════════════════════════════════════════════════════════════════════════════

# Mangum adapter for AWS Lambda
handler = Mangum(app, lifespan="off")


# Direct invocation support (for testing)
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
