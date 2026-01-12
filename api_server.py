"""
FastAPI Server for Finance AgentV2 Analysis Pipeline

Provides endpoints to run financial analysis in parallel.
"""

from datetime import datetime, timezone
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from mongo_api_server import router
from finance_agent_server import agent_router

app = FastAPI(
    title="Finance AgentV2 API",
    description="Multi-agent financial analysis pipeline with parallel execution",
    version="2.0.0"
    )

app.include_router(router)
app.include_router(agent_router)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allow all HTTP methods
    allow_headers=["*"],  # Allow all headers
)


# ═══════════════════════════════════════════════════════════════════════════════
# API ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════════

@app.get("/")
async def root():
    """Root endpoint with API info."""
    return {
        "name": "Finance AgentV2 API",
        "version": "2.0.0",
        "endpoints": {
            "/analyze/all": "Run all analysis types in parallel",
            "/analyze/{type}": "Run single analysis type (debt, liquidity, qoe, asset)",
            "/health": "Health check"
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)