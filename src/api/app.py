"""FastAPI application for incident analysis.

This module provides REST API endpoints for analyzing incidents using RAG.
Includes structured logging for evaluation and monitoring.
"""

import uuid
import time
import structlog
from datetime import datetime
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from src.retrieval.chain import IncidentAnalyzer
from src.ingestion.vector_store import VectorStoreManager
from src.config import settings


# Configure structured logging
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer()
    ]
)
logger = structlog.get_logger()


# Pydantic models for request/response
class AnalyzeIncidentRequest(BaseModel):
    """Request model for incident analysis."""
    raw_log: str = Field(..., description="Raw error log text")
    service_name: Optional[str] = Field(None, description="Service name for filtering")
    namespace: Optional[str] = Field(None, description="Pinecone namespace")


class RetrievedDocument(BaseModel):
    """Model for retrieved document in response."""
    content: str
    metadata: Dict[str, Any]
    similarity_score: float
    rank: int


class AnalyzeIncidentResponse(BaseModel):
    """Response model for incident analysis."""
    request_id: str
    analysis: str
    retrieved_documents: List[RetrievedDocument]
    similarity_scores: List[float]
    confidence: str
    normalized_query: str
    filter_applied: Dict[str, Any]
    response_time_ms: float


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    timestamp: str
    index_stats: Optional[Dict[str, Any]] = None


# Global instances
analyzer: Optional[IncidentAnalyzer] = None
vector_store_manager: Optional[VectorStoreManager] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup/shutdown events."""
    # Startup
    global analyzer, vector_store_manager
    
    logger.info("Initializing application...")
    
    try:
        vector_store_manager = VectorStoreManager()
        analyzer = IncidentAnalyzer(vector_store_manager=vector_store_manager)
        logger.info("Application initialized successfully")
    except Exception as e:
        logger.error("Failed to initialize application", error=str(e))
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down application...")


# Create FastAPI app
app = FastAPI(
    title="Internal Tool Failure Memory System",
    description="RAG-based incident analysis system for root-cause analysis",
    version="0.1.0",
    lifespan=lifespan
)


# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_request_id_middleware(request: Request, call_next):
    """Add request ID to all requests."""
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    
    return response


@app.get("/", response_model=Dict[str, str])
async def root():
    """Root endpoint."""
    return {
        "message": "Internal Tool Failure Memory System API",
        "version": "0.1.0",
        "docs": "/docs"
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint with index statistics."""
    try:
        stats = None
        if vector_store_manager:
            try:
                stats = vector_store_manager.get_index_stats()
            except Exception as e:
                logger.warning("Could not fetch index stats", error=str(e))
        
        return HealthResponse(
            status="healthy",
            timestamp=datetime.utcnow().isoformat(),
            index_stats=stats
        )
    except Exception as e:
        logger.error("Health check failed", error=str(e))
        raise HTTPException(status_code=503, detail="Service unhealthy")


@app.post("/analyze-incident", response_model=AnalyzeIncidentResponse)
async def analyze_incident(request: Request, incident: AnalyzeIncidentRequest):
    """Analyze an incident and provide root-cause analysis.
    
    This endpoint:
    1. Normalizes the raw log
    2. Performs similarity search (with optional service_name filtering)
    3. Runs retrieval chain with anti-hallucination prompt
    4. Logs similarity scores for evaluation
    
    Args:
        incident: Incident analysis request
        
    Returns:
        Analysis results with retrieved documents and confidence score
    """
    request_id = request.state.request_id
    start_time = time.time()
    
    try:
        # Validate analyzer is initialized
        if analyzer is None:
            raise HTTPException(
                status_code=503,
                detail="Analyzer not initialized"
            )
        
        # Log request
        logger.info(
            "analyze_incident_request",
            request_id=request_id,
            service_name=incident.service_name,
            log_length=len(incident.raw_log)
        )
        
        # Perform analysis
        result = analyzer.analyze_incident(
            raw_log=incident.raw_log,
            service_name=incident.service_name,
            namespace=incident.namespace
        )
        
        # Calculate response time
        response_time_ms = (time.time() - start_time) * 1000
        
        # Log analysis results for evaluation
        logger.info(
            "analyze_incident_response",
            request_id=request_id,
            service_name=incident.service_name,
            similarity_scores=result["similarity_scores"],
            confidence=result["confidence"],
            retrieved_count=len(result["retrieved_documents"]),
            response_time_ms=response_time_ms,
            normalized_query=result["normalized_query"][:200]  # Truncate for logging
        )
        
        # Check for low similarity (potential failure case)
        if result["similarity_scores"] and max(result["similarity_scores"]) < settings.similarity_threshold:
            logger.warning(
                "low_similarity_retrieval",
                request_id=request_id,
                max_similarity=max(result["similarity_scores"]),
                threshold=settings.similarity_threshold
            )
        
        # Check for high variance (noisy retrieval)
        if len(result["similarity_scores"]) > 1:
            variance = sum((x - sum(result["similarity_scores"]) / len(result["similarity_scores"])) ** 2 
                          for x in result["similarity_scores"]) / len(result["similarity_scores"])
            if variance > 0.1:
                logger.warning(
                    "high_variance_retrieval",
                    request_id=request_id,
                    variance=variance,
                    scores=result["similarity_scores"]
                )
        
        # Format response
        response = AnalyzeIncidentResponse(
            request_id=request_id,
            analysis=result["analysis"],
            retrieved_documents=[
                RetrievedDocument(**doc) for doc in result["retrieved_documents"]
            ],
            similarity_scores=result["similarity_scores"],
            confidence=result["confidence"],
            normalized_query=result["normalized_query"],
            filter_applied=result["filter_applied"],
            response_time_ms=response_time_ms
        )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "analyze_incident_error",
            request_id=request_id,
            error=str(e),
            error_type=type(e).__name__
        )
        raise HTTPException(
            status_code=500,
            detail=f"Analysis failed: {str(e)}"
        )


@app.post("/analyze-batch")
async def analyze_batch(request: Request, incidents: List[AnalyzeIncidentRequest]):
    """Analyze multiple incidents in batch.
    
    Args:
        incidents: List of incident analysis requests
        
    Returns:
        List of analysis results
    """
    request_id = request.state.request_id
    
    try:
        if analyzer is None:
            raise HTTPException(
                status_code=503,
                detail="Analyzer not initialized"
            )
        
        logger.info(
            "analyze_batch_request",
            request_id=request_id,
            batch_size=len(incidents)
        )
        
        # Convert to format expected by batch_analyze
        logs = [
            {
                "raw_log": inc.raw_log,
                "service_name": inc.service_name
            }
            for inc in incidents
        ]
        
        # Perform batch analysis
        results = analyzer.batch_analyze(logs, namespace=incidents[0].namespace if incidents else None)
        
        logger.info(
            "analyze_batch_response",
            request_id=request_id,
            batch_size=len(results)
        )
        
        return {
            "request_id": request_id,
            "results": results,
            "total": len(results)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "analyze_batch_error",
            request_id=request_id,
            error=str(e)
        )
        raise HTTPException(
            status_code=500,
            detail=f"Batch analysis failed: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
