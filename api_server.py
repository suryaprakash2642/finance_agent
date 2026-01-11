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


# ═══════════════════════════════════════════════════════════════════════════════
# FASTAPI APP
# ═══════════════════════════════════════════════════════════════════════════════

app = FastAPI(
    title="Finance AgentV2 API",
    description="Multi-agent financial analysis pipeline with parallel execution",
    version="2.0.0",
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allow all HTTP methods
    allow_headers=["*"],  # Allow all headers
)

# Thread pool for running blocking analysis tasks
executor = ThreadPoolExecutor(max_workers=4)


# ═══════════════════════════════════════════════════════════════════════════════
# REQUEST/RESPONSE MODELS
# ═══════════════════════════════════════════════════════════════════════════════

class AnalysisRequest(BaseModel):
    """Request model for analysis endpoints."""
    company_name: Optional[str] = None
    input_data: Optional[Dict[str, Any]] = None
    input_file: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "company_name": "BHEL",
                "input_data": None,
                "input_file": None
            }
        }


class SingleAnalysisResult(BaseModel):
    """Result for a single analysis type."""
    analysis_type: str
    success: bool
    company: Optional[str] = None
    score: Optional[int] = None
    state: Optional[str] = None
    conviction: Optional[str] = None
    bull_thesis: Optional[str] = None
    bear_thesis: Optional[str] = None
    debate_rounds: Optional[int] = None
    termination_reason: Optional[str] = None
    error: Optional[str] = None


class ParallelAnalysisResponse(BaseModel):
    """Response for parallel analysis endpoint."""
    request_id: str
    timestamp: str
    company: str
    total_analyses: int
    successful: int
    failed: int
    results: List[SingleAnalysisResult]


# ═══════════════════════════════════════════════════════════════════════════════
# CORE ANALYSIS FUNCTION
# ═══════════════════════════════════════════════════════════════════════════════

def run_single_analysis(
    input_source: Union[str, Dict],
    analysis_type: str,
    llm: FinanceAgentLLM
) -> SingleAnalysisResult:
    """
    Run a single analysis type and return structured results.
    
    Args:
        input_source: File path or dictionary with input data
        analysis_type: One of 'debt', 'liquidity', 'qoe', 'asset'
        llm: LLM client instance
        
    Returns:
        SingleAnalysisResult with analysis outcome
    """
    try:
        # Transform data
        data = load_and_transform_data(input_source, analysis_type)
        company = data.get('company', 'Unknown')
        
        # Initialize event store and run_id
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        run_id = f"run_{analysis_type}_{timestamp}"
        event_store = InMemoryEventStore(enforce_acl=False)
        
        # Execute pipeline
        facts = ingest_facts(data, run_id, event_store)
        
        # Run debate loop
        debate_result = run_debate_loop(
            facts=facts,
            run_id=run_id,
            event_store=event_store,
            llm=llm,
            company=company,
            max_rounds=3,
            convergence_threshold=0.70,
            gap_threshold=30.0
        )
        
        # Resolve debate
        resolution, resolution_data = resolve_debate(
            debate_result=debate_result,
            facts=facts,
            run_id=run_id,
            event_store=event_store,
            llm=llm
        )
        
        # Generate decision
        decision = generate_judge_decision(
            facts=facts,
            hypotheses=debate_result.final_hypotheses,
            llm_hypotheses=debate_result.llm_hypotheses,
            attacks=debate_result.final_attacks,
            attack_data_list=debate_result.attack_data_list,
            resolution=resolution,
            resolution_data=resolution_data,
            run_id=run_id,
            llm=llm,
            debate_result=debate_result
        )
        
        # Trace timeline
        timeline = trace_timeline(run_id, event_store)
        
        # Generate report
        report = generate_report(
            company=company,
            run_id=run_id,
            facts=facts,
            hypotheses=debate_result.final_hypotheses,
            llm_hypotheses=debate_result.llm_hypotheses,
            attacks=debate_result.final_attacks,
            attack_data_list=debate_result.attack_data_list,
            resolution=resolution,
            resolution_data=resolution_data,
            decision=decision,
            timeline=timeline,
            debate_result=debate_result
        )
        
        # Save report locally - use /tmp in Lambda (read-only filesystem)
        if os.environ.get('AWS_LAMBDA_FUNCTION_NAME'):
            reports_dir = Path(tempfile.gettempdir()) / "reports"
        else:
            reports_dir = Path(__file__).parent / "reports"
        reports_dir.mkdir(exist_ok=True)
        file_prefix = f"{company}_{analysis_type}_{run_id}".replace(" ", "_").lower()
        md_path = reports_dir / f"{file_prefix}.md"
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(report)
        # Prepare report document for MongoDB storage
        import dataclasses
        from enum import Enum
        def to_safe_dict(obj):
            if obj is None:
                return None
            # Handle enums first
            if isinstance(obj, Enum):
                return obj.value
            # Handle Pydantic models
            if hasattr(obj, 'model_dump'):
                # model_dump() returns a dict, but may still contain enums/complex types
                return to_safe_dict(obj.model_dump())
            elif hasattr(obj, 'dict'):
                return to_safe_dict(obj.dict())
            # Handle dataclasses
            elif dataclasses.is_dataclass(obj) and not isinstance(obj, type):
                return to_safe_dict(dataclasses.asdict(obj))
            # Handle lists/tuples
            elif isinstance(obj, (list, tuple)):
                return [to_safe_dict(item) for item in obj]
            # Handle dicts
            elif isinstance(obj, dict):
                return {str(k): to_safe_dict(v) for k, v in obj.items()}
            # Handle basic types that MongoDB can store
            elif isinstance(obj, (str, int, float, bool)):
                return obj
            # datetime is fine for MongoDB
            elif hasattr(obj, 'isoformat'):
                return obj
            # Fallback to string
            return str(obj)
        
        report_doc = {
            "company": company,
            "run_id": run_id,
            "timestamp": timestamp,
            "analysis_type": analysis_type,
            "decision_score": decision.score,
            "decision_state": decision.state.value,
            "resolution": to_safe_dict(resolution),
            "resolution_data": resolution_data,  # Already a dict
            "debate_result": to_safe_dict(debate_result),
            "report_content": report,
            "created_at": datetime.now(timezone.utc),
            "facts": [to_safe_dict(f) for f in facts],
            "hypotheses": [to_safe_dict(h) for h in debate_result.final_hypotheses],
            "attacks": [to_safe_dict(a) for a in debate_result.final_attacks],
            "decision_details": to_safe_dict(decision),
            "timeline": [to_safe_dict(t) for t in timeline] if hasattr(timeline, '__iter__') else to_safe_dict(timeline)
        }
        
        # Save report to MongoDB
        print(f"  💾 Saving {analysis_type} report to MongoDB...")
        success = save_analysis_report(report_doc)
        
        if success:
            output_location = "MongoDB (agent_analysis_output)"
        else:
            output_location = "FAILED TO SAVE (Check .env or MongoDB)"
        
        print(f"  📍 Output: {output_location}, Local: {md_path.name}")
        
        return SingleAnalysisResult(
            analysis_type=analysis_type,
            success=True,
            company=company,
            score=decision.score,
            state=decision.state.value,
            conviction=decision.conviction.value,
            bull_thesis=decision.bull_thesis[:500] if decision.bull_thesis else None,
            bear_thesis=decision.bear_thesis[:500] if decision.bear_thesis else None,
            debate_rounds=debate_result.rounds_completed,
            termination_reason=debate_result.termination_reason,
        )
        
    except Exception as e:
        return SingleAnalysisResult(
            analysis_type=analysis_type,
            success=False,
            error=str(e)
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


@app.post("/analyze/all", response_model=ParallelAnalysisResponse)
async def analyze_all_parallel(request: AnalysisRequest):
    """
    Run ALL analysis types (debt, liquidity, qoe, asset) in parallel.
    
    This endpoint executes all four financial analysis pipelines concurrently,
    returning consolidated results when all complete.
    """
    request_id = str(uuid4())
    analysis_types = ["debt", "liquidity", "qoe", "asset"]
    
    # Resolve input source
    input_source = None
    company_name = "Unknown"
    
    if request.input_data:
        input_source = request.input_data
        company_name = request.input_data.get("company", "Unknown")
    elif request.input_file:
        input_source = request.input_file
        company_name = Path(request.input_file).stem
    elif request.company_name:
        # Try MongoDB lookup
        mongo_data = get_company_data(request.company_name)
        if mongo_data:
            input_source = mongo_data
            company_name = request.company_name
        else:
            # Try file patterns
            candidates = [
                f"input_{request.company_name}.txt",
                f"input_{request.company_name.lower()}.txt",
                f"{request.company_name}.json",
            ]
            for cand in candidates:
                if Path(cand).exists():
                    input_source = cand
                    company_name = request.company_name
                    break
    
    if not input_source:
        raise HTTPException(
            status_code=400,
            detail="No valid input source provided. Provide company_name, input_data, or input_file."
        )
    
    # Initialize LLM client
    try:
        llm = FinanceAgentLLM(use_azure=False)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to initialize LLM client: {e}")
    
    # Run all analyses in parallel using asyncio
    loop = asyncio.get_event_loop()
    
    async def run_async_analysis(analysis_type: str) -> SingleAnalysisResult:
        """Wrapper to run blocking analysis in thread pool."""
        return await loop.run_in_executor(
            executor,
            run_single_analysis,
            input_source,
            analysis_type,
            llm
        )
    
    # Execute all analyses concurrently
    tasks = [run_async_analysis(at) for at in analysis_types]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Process results
    processed_results = []
    successful = 0
    failed = 0
    
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            processed_results.append(SingleAnalysisResult(
                analysis_type=analysis_types[i],
                success=False,
                error=str(result)
            ))
            failed += 1
        else:
            processed_results.append(result)
            if result.success:
                successful += 1
            else:
                failed += 1
    
    return ParallelAnalysisResponse(
        request_id=request_id,
        timestamp=datetime.now(timezone.utc).isoformat(),
        company=company_name,
        total_analyses=len(analysis_types),
        successful=successful,
        failed=failed,
        results=processed_results
    )


@app.post("/analyze/{analysis_type}", response_model=SingleAnalysisResult)
async def analyze_single(analysis_type: str, request: AnalysisRequest):
    """
    Run a single analysis type.
    
    Args:
        analysis_type: One of 'debt', 'liquidity', 'qoe', 'asset'
    """
    valid_types = ["debt", "liquidity", "qoe", "asset"]
    if analysis_type not in valid_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid analysis type. Must be one of: {valid_types}"
        )
    
    # Resolve input source
    input_source = None
    
    if request.input_data:
        input_source = request.input_data
    elif request.input_file:
        input_source = request.input_file
    elif request.company_name:
        mongo_data = get_company_data(request.company_name)
        if mongo_data:
            input_source = mongo_data
        else:
            candidates = [
                f"input_{request.company_name}.txt",
                f"input_{request.company_name.lower()}.txt",
                f"{request.company_name}.json",
            ]
            for cand in candidates:
                if Path(cand).exists():
                    input_source = cand
                    break
    
    if not input_source:
        raise HTTPException(
            status_code=400,
            detail="No valid input source provided."
        )
    
    # Initialize LLM
    try:
        llm = FinanceAgentLLM(use_azure=False)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to initialize LLM: {e}")
    
    # Run analysis in thread pool
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(
        executor,
        run_single_analysis,
        input_source,
        analysis_type,
        llm
    )
    
    return result


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN ENTRY POINT
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
