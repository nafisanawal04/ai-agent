"""REST API endpoints."""
from fastapi import APIRouter, HTTPException, UploadFile, File
import os
import shutil
from app.services.rag_service import get_rag_service
from app.config import settings
from typing import Optional
import logging

from app.models.schemas import QueryRequest, QueryResponse, NavigateRequest, NavigateResponse, RouteInfo
from app.core.agent import run_agent
from app.utils.helpers import generate_session_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ai-agent", tags=["AI Agent"])


@router.post("/query", response_model=QueryResponse)
async def query(request: QueryRequest):
    """
    Process a text-based query using the AI agent.
    
    This is the central dispatcher that determines the query intent
    and routes it to the appropriate logic.
    """
    try:
        logger.info(f"Received central query: {request.message[:100]}...")
        
        # Generate session ID if not provided
        session_id = request.session_id or generate_session_id()
        
        # Run the agent (the agent now returns a category)
        result = await run_agent(
            query=request.message, 
            session_id=session_id
        )
        category = result.get("category", "general")
        
        logger.info(f"Query categorized as: {category}")
        
        return QueryResponse(
            content=result["content"],
            category=category,
            tool_used=result["tool_used"],
            session_id=result["session_id"],
            target_route=result.get("target_route"),
            metadata=result.get("metadata", {})
        )
        
    except Exception as e:
        logger.error(f"Error in dispatcher: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to process query: {str(e)}")


@router.post("/navigate", response_model=NavigateResponse)
async def navigate(request: NavigateRequest):
    """
    Process navigation commands directly.
    """
    try:
        logger.info(f"Received navigation command: {request.command}")
        
        # We can use the agent here as well for smarter parsing
        result = await run_agent(
            query=f"Internal Navigation Command: {request.command}. Current page: {request.context or 'unknown'}",
            session_id="nav_session"
        )
        
        target_route = result.get("target_route")
        if target_route:
            return NavigateResponse(
                targetRoute=target_route,
                action="navigate",
                message=result["content"]
            )
        else:
            return NavigateResponse(
                targetRoute="",
                action="none",
                message="I couldn't identify where you want to go. Please try saying 'take me to stats' or 'go to dashboard'."
            )
            
    except Exception as e:
        logger.error(f"Error in navigation endpoint: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Navigation failed: {str(e)}")


@router.get("/available-routes", response_model=list[RouteInfo])
async def get_available_routes():
    """
    Get all navigable routes with descriptions.
    """
    return [
        RouteInfo(name="Dashboard", path="#dashboard", description="Main overview of season progress and next matches"),
        RouteInfo(name="Players", path="#players", description="Player list, stats, and injury reports"),
        RouteInfo(name="Stats", path="#stats", description="Detailed tactical and team performance statistics"),
        RouteInfo(name="Settings", path="#settings", description="App configuration and user profile")
    ]


@router.post("/football-query", response_model=QueryResponse)
async def football_query(request: QueryRequest):
    """Legacy endpoint: now routes to central query dispatcher."""
    return await query(request)


@router.post("/training-advice", response_model=QueryResponse)
async def training_advice(request: QueryRequest):
    """Legacy endpoint: now routes to central query dispatcher."""
    return await query(request)


@router.post("/tactical-analysis", response_model=QueryResponse)
async def tactical_analysis(request: QueryRequest):
    """Legacy endpoint: now routes to central query dispatcher."""
    return await query(request)


@router.post("/context-aware-query", response_model=QueryResponse)
async def context_aware_query(request: QueryRequest):
    """Legacy endpoint: now routes to central query dispatcher."""
    return await query(request)


@router.post("/upload", response_model=dict)
async def upload_file(file: UploadFile = File(...)):
    """
    Upload and ingest a file (Excel or Text) into the RAG system.
    """
    try:
        # Create uploads directory if it doesn't exist
        os.makedirs(settings.UPLOADS_DIR, exist_ok=True)
        
        file_path = os.path.join(settings.UPLOADS_DIR, file.filename)
        
        # Save file
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Clear RAG cache to ensure new data is picked up
        rag_service = get_rag_service()
        rag_service.clear_cache()
        
        file_ext = os.path.splitext(file.filename)[1].lower()
        if file_ext not in [".xlsx", ".xls", ".txt", ".md", ".pdf"]:
            return {"status": "error", "message": f"Unsupported file type: {file_ext}"}
            
        return {
            "status": "success",
            "filename": file.filename,
            "message": "File uploaded successfully"
        }
        
    except Exception as e:
        logger.error(f"Error uploading file: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to upload file: {str(e)}")


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "ai-agent"}

