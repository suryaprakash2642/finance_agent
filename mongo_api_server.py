from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from mongo import db
from datetime import datetime
import httpx
import re
import os
from typing import Optional
from dotenv import load_dotenv
load_dotenv()

# router = APIRouter(prefix="/test", tags=["test"])
router = APIRouter(prefix='/db', tags=["db"])

# FA_API_BASE = os.getenv("FA_API_BASE")

class AnalyzeRequest(BaseModel):
    ticker: str

@router.get("/ping")
async def ping():
    return {"status": "ok"}

@router.post("/insert")
async def insert_test():
    doc = {
        "message": "Hello MongoDB",
        "created_at": datetime.utcnow()
    }
    await db.test_collection.insert_one(doc)
    return {"inserted": True}


# @router.post("/analyze")
# async def analyze(request: AnalyzeRequest):
#     try:
#         async with httpx.AsyncClient() as client:
#             response = await client.post(f"{FA_API_BASE}/analyze/all",
#                                          json={"company_name": request.ticker},
#                                          timeout=120,
#                                          headers={"Content-Type": "application/json"}
#                                          )
#             response.raise_for_status()
#             return {
#                 "company": request.ticker,
#                 "fa_status": response.json()
#             }
#     # except httpx.HTTPStatusError as e:
#     #     raise HTTPException(status_code=e.response.status_code, detail=e.response.text)
#     except httpx.HTTPStatusError as e:
#         raise HTTPException(
#             status_code=502,
#             detail={
#                 "source": "finance-agent",
#                 "status": e.response.status_code,
#                 "message": e.response.text,
#                 "upstream_url": f"{FA_API_BASE}/analyze/all"
#             }
#         )
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

from bson import ObjectId

def serialize_mongo(doc):
    if isinstance(doc, list):
        return [serialize_mongo(d) for d in doc]
    if isinstance(doc, dict):
        return {
            k: str(v) if isinstance(v, ObjectId) else v
            for k, v in doc.items()
        }
    return doc

@router.get("/companies")
async def list_companies():
    companies = await db.agent_analysis_output.distinct("company")
    return {"companies": companies}

@router.get("/tickers")
async def list_tickers():
    tickers = await db.nse_tickers_info.find({}, {"_id": 0, "ticker": 1, "company_name": 1}).to_list(length=None)
    return {"tickers": tickers}

@router.get("/agent_analysis_output")
async def get_agent_analysis_output(
    company: Optional[str] = None,
    analysis_type: Optional[str] = None,
    run_id: Optional[str] = None,
):
    query = {}

    if company:
        query["company"] = {"$regex": f"^{company}$", "$options": "i"}

    if analysis_type:
        query["analysis_type"] = {"$regex": f"^{analysis_type}$", "$options": "i"}

    if run_id:
        query["run_id"] = run_id

    docs = await db.agent_analysis_output.find(query).to_list(length=None)

    return {
        "count": len(docs),
        "agent_analysis_output": serialize_mongo(docs),
    }

@router.get("/final_output_table")
async def get_final_output_table(company: str | None = None):
    query = {}
    if company:
        query["company"] = {"$regex": f"^{company}$", "$options": "i"}

    docs = await db.Final_Output_Table.find(query).to_list(length=None)
    return {"final_output_table": serialize_mongo(docs)}