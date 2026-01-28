"""
AI Digital Human Real-time Interaction System
Main Application Entry Point

Commercial-grade system for real-time AI digital human voice interaction
"""

import asyncio
import sys
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from config import settings
from api.routes import router
from api.websocket import websocket_router
from services.session_manager import session_manager
from services.asr_service import asr_service
from services.llm_service import llm_service
from services.tts_service import tts_service
from services.lipsync_service import lipsync_service
from services.webrtc_service import webrtc_service
from services.stream_service import stream_service
from services.pipeline import pipeline


# Configure logging
def setup_logging():
    """Configure Loguru logging"""
    logger.remove()
    
    # Console handler
    logger.add(
        sys.stdout,
        format=settings.monitoring.log_format,
        level=settings.monitoring.log_level,
        colorize=True
    )
    
    # File handler
    logger.add(
        "logs/app.log",
        rotation="100 MB",
        retention="30 days",
        compression="gz",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
        level="DEBUG"
    )
    
    # Error file handler
    logger.add(
        "logs/error.log",
        rotation="50 MB",
        retention="30 days",
        level="ERROR",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}"
    )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    """Application lifespan management"""
    # Startup
    logger.info("Starting AI Digital Human System...")
    
    setup_logging()
    
    # Initialize all services
    try:
        await asyncio.gather(
            session_manager.initialize(),
            asr_service.initialize(),
            llm_service.initialize(),
            tts_service.initialize(),
            lipsync_service.initialize(),
            webrtc_service.initialize(),
            stream_service.initialize(),
            pipeline.initialize()
        )
        logger.info("All services initialized successfully")
    except Exception as e:
        logger.error(f"Service initialization failed: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Shutting down AI Digital Human System...")
    
    await asyncio.gather(
        session_manager.shutdown(),
        asr_service.shutdown(),
        llm_service.shutdown(),
        tts_service.shutdown(),
        lipsync_service.shutdown(),
        webrtc_service.shutdown(),
        stream_service.shutdown(),
        pipeline.shutdown(),
        return_exceptions=True
    )
    
    logger.info("Shutdown complete")


# Create FastAPI application
app = FastAPI(
    title="AI Digital Human Real-time Interaction System",
    description="""
    Commercial-grade AI Digital Human System for real-time voice interaction.
    
    ## Features
    - Real-time voice interaction via WebRTC
    - Streaming ASR with VAD detection
    - Streaming LLM response generation
    - Streaming TTS synthesis
    - Real-time lip sync generation
    - Voice interruption support
    - Session and context management
    
    ## Architecture
    - WebRTC for low-latency audio/video
    - SRS media server for stream routing
    - Faster Whisper for ASR
    - OpenAI/Anthropic LLM integration
    - Edge TTS/Azure TTS for speech synthesis
    - Custom lip sync generation
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Add middlewares
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.server.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=1000)


# Exception handlers
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc) if settings.server.debug else None
        }
    )


# Include routers
app.include_router(router, prefix=settings.server.api_prefix)
app.include_router(websocket_router, prefix=settings.server.api_prefix)


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": "AI Digital Human Real-time Interaction System",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs"
    }


# Health check endpoint (outside API prefix)
@app.get("/health")
async def health():
    """Health check"""
    return {"status": "healthy"}


# Metrics endpoint for Prometheus
@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint"""
    if not settings.monitoring.metrics_enabled:
        return JSONResponse(
            status_code=404,
            content={"error": "Metrics disabled"}
        )
    
    # Basic metrics
    active_sessions = await session_manager.get_active_sessions()
    
    metrics_text = f"""
# HELP digital_human_active_sessions Number of active sessions
# TYPE digital_human_active_sessions gauge
digital_human_active_sessions {len(active_sessions)}

# HELP digital_human_webrtc_connections Number of WebRTC connections
# TYPE digital_human_webrtc_connections gauge
digital_human_webrtc_connections {len(webrtc_service._connections)}
"""
    
    return metrics_text


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=settings.server.host,
        port=settings.server.port,
        workers=settings.server.workers,
        reload=settings.server.debug,
        log_level=settings.monitoring.log_level.lower()
    )
