"""
FastAPI Web Application for Hindi Audio Processing
"""

import asyncio
import logging
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from models.matchmaking_models import (
    WebUIResponse, ProcessingJob, MatchmakingCallSummary
)
from services.processor import create_hindi_audio_processor
# from services.matchmaking_analysis_service import create_matchmaking_analysis_service
from models.audio_models import STTEngine
from config.settings import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Hindi Audio Processor - Matchmaking Analysis",
    description="AI-powered Hindi call analysis for matchmaking business",
    version="1.0.0"
)

# Create directories
os.makedirs("static", exist_ok=True)
os.makedirs("templates", exist_ok=True)
os.makedirs("uploads", exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Setup templates
templates = Jinja2Templates(directory="templates")

# In-memory job storage (in production, use Redis or database)
processing_jobs: Dict[str, ProcessingJob] = {}


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Main UI page"""
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/api/upload")
async def upload_audio(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    output_language: str = Form("english")
):
    """Upload and process audio file"""
    try:
        # Validate file
        if not file.filename:
            raise HTTPException(status_code=400, detail="No file provided")
        
        # Check file extension
        allowed_extensions = {'.mp3', '.wav', '.m4a', '.flac', '.ogg'}
        file_extension = Path(file.filename).suffix.lower()
        if file_extension not in allowed_extensions:
            raise HTTPException(
                status_code=400, 
                detail=f"Unsupported file format. Allowed: {', '.join(allowed_extensions)}"
            )
        
        # Generate job ID
        job_id = str(uuid.uuid4())
        
        # Save upload file
        upload_path = Path("uploads") / f"{job_id}_{file.filename}"
        with open(upload_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
        
        # Create processing job
        job = ProcessingJob(
            job_id=job_id,
            filename=file.filename,
            status="pending",
            output_language=output_language
        )
        processing_jobs[job_id] = job
        
        # Start background processing
        background_tasks.add_task(process_audio_background, job_id, str(upload_path), output_language)
        
        return WebUIResponse(
            success=True,
            message="File uploaded successfully. Processing started.",
            job_id=job_id
        )
        
    except Exception as e:
        logger.error(f"Upload error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/status/{job_id}")
async def get_job_status(job_id: str):
    """Get processing job status"""
    if job_id not in processing_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = processing_jobs[job_id]
    return WebUIResponse(
        success=True,
        message=f"Job status: {job.status}",
        job_id=job_id,
        data={
            "status": job.status,
            "filename": job.filename,
            "created_at": job.created_at.isoformat(),
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            "output_language": job.output_language
        }
    )


@app.get("/api/result/{job_id}")
async def get_job_result(job_id: str):
    """Get processing job result"""
    if job_id not in processing_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = processing_jobs[job_id]
    
    if job.status == "failed":
        return WebUIResponse(
            success=False,
            message="Processing failed",
            job_id=job_id,
            error=job.error
        )
    
    if job.status != "completed":
        return WebUIResponse(
            success=False,
            message="Processing not completed yet",
            job_id=job_id
        )
    
    return WebUIResponse(
        success=True,
        message="Processing completed successfully",
        job_id=job_id,
        data=job.result
    )


@app.get("/api/jobs")
async def list_jobs():
    """List all processing jobs"""
    jobs_data = []
    for job in processing_jobs.values():
        jobs_data.append({
            "job_id": job.job_id,
            "filename": job.filename,
            "status": job.status,
            "created_at": job.created_at.isoformat(),
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
            "output_language": job.output_language
        })
    
    return WebUIResponse(
        success=True,
        message=f"Found {len(jobs_data)} jobs",
        data={"jobs": jobs_data}
    )


async def process_audio_background(job_id: str, file_path: str, output_language: str):
    """Background task to process audio file"""
    try:
        # Update job status
        processing_jobs[job_id].status = "processing"
        
        # Create processor with matchmaking analysis
        processor = create_hindi_audio_processor(output_language)
        
        # Process the audio file
        result = await processor.process_audio_file(file_path)
        
        if result.success:
            # Prepare result data using the matchmaking analysis from ProcessingResult
            result_data = {
                "file_path": file_path,
                "processing_time": result.total_processing_time,
                "audio_duration": result.audio_duration,
                "stt_result": {
                    "transcript": result.stt_result.transcript,
                    "confidence": result.stt_result.confidence,
                    "engine_used": result.stt_result.engine_used.value,
                    "word_count": result.stt_result.word_count
                },
                "matchmaking_analysis": result.matchmaking_analysis.model_dump() if hasattr(result.matchmaking_analysis, 'model_dump') else result.matchmaking_analysis,
                "disposition": {
                    "type": result.disposition.disposition_type.value,
                    "customer_satisfaction": result.disposition.customer_satisfaction,
                    "agent_performance": result.disposition.agent_performance,
                    "call_quality": result.disposition.call_quality
                }
            }
            
            # Update job with results
            processing_jobs[job_id].status = "completed"
            processing_jobs[job_id].completed_at = datetime.now()
            processing_jobs[job_id].result = result_data
            
        else:
            # Processing failed
            processing_jobs[job_id].status = "failed"
            processing_jobs[job_id].error = "Processing failed"
            processing_jobs[job_id].completed_at = datetime.now()
            
    except Exception as e:
        logger.error(f"Background processing error for job {job_id}: {e}")
        processing_jobs[job_id].status = "failed"
        processing_jobs[job_id].error = str(e)
        processing_jobs[job_id].completed_at = datetime.now()
    
    finally:
        # Clean up uploaded file
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            logger.warning(f"Failed to clean up file {file_path}: {e}")


if __name__ == "__main__":
    uvicorn.run(
        "web_app:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
     
        log_level="info"
    )