"""
FastAPI Server for Finance AgentV2 Analysis Pipeline

Provides endpoints to run financial analysis in parallel.
"""

import asyncio
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import tempfile
from typing import Any, Dict, List, Optional, Union
from uuid import uuid4

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

# Import pipeline components
from run_pipeline import (
    load_and_transform_data,
    run_analysis_for_file,
    ingest_facts,
    run_debate_loop,
    resolve_debate,
    generate_judge_decision,
    trace_timeline,
    apply_policy_enforcement,
    record_outcome_feedback,
    generate_report,
)

from mongodb_connections import get_company_data, save_analysis_report
from src.blackboard import InMemoryEventStore
from src.blackboard.llm_client import FinanceAgentLLM
from configs import base_config
from mongo_api_server import router
from finance_agent_server_1 import agent_router

app = FastAPI(
    title="Finance AgentV2 API",
    description="Multi-agent financial analysis pipeline with parallel execution",
    version="2.0.0")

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

