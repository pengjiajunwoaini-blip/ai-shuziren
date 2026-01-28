"""
REST API Routes for AI Digital Human System
"""

from fastapi import APIRouter, HTTPException, Depends, Request, Response
from fastapi.responses import StreamingResponse
from typing import Optional, Dict, Any, List
from pydantic import BaseModel
from loguru import logger
import json

from config import settings
from models.session import Session, SessionCreate, SessionUpdate, SessionResponse, SessionStatus
from models.stream import StreamType, StreamAuthRequest, StreamAuthResponse, WebRTCOffer, WebRTCAnswer
from models.user import User, UserCreate, TokenResponse
from services.session_manager import session_manager
from services.stream_service import stream_service
from services.webrtc_service import webrtc_service
from services.tts_service import tts_service
from services.pipeline import pipeline


router = APIRouter()


# ==================== Session APIs ====================

class SessionCreateRequest(BaseModel):
    user_id: Optional[str] = None
    device_info: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None


class SessionStartResponse(BaseModel):
    session_id: str
    status: str
    webrtc_config: Dict[str, Any]
    stream_config: Dict[str, Any]


@router.post("/sessions", response_model=SessionResponse)
async def create_session(request: SessionCreateRequest):
    """Create a new interaction session"""
    try:
        session = await session_manager.create_session(
            SessionCreate(
                user_id=request.user_id,
                device_info=request.device_info,
                metadata=request.metadata
            )
        )
        
        # Create upstream stream for user audio
        upstream = await stream_service.create_stream(
            session.id,
            StreamType.UPSTREAM,
            request.user_id
        )
        
        # Create downstream stream for AI output
        downstream = await stream_service.create_stream(
            session.id,
            StreamType.DOWNSTREAM,
            request.user_id
        )
        
        # Update session with stream info
        await session_manager.update_stream_state(
            session.id,
            upstream_id=upstream.id,
            downstream_id=downstream.id
        )
        
        return SessionResponse(
            id=session.id,
            user_id=session.user_id,
            status=session.status,
            created_at=session.created_at,
            stream_config={
                "upstream": {
                    "id": upstream.id,
                    "rtmp_url": upstream.rtmp_url,
                    "webrtc_url": upstream.webrtc_url
                },
                "downstream": {
                    "id": downstream.id,
                    "rtmp_url": downstream.rtmp_url,
                    "webrtc_url": downstream.webrtc_url,
                    "hls_url": downstream.hls_url
                }
            },
            webrtc_config={
                "ice_servers": [
                    {"urls": url} for url in settings.webrtc.stun_servers
                ] + [
                    {
                        "urls": url,
                        "username": settings.webrtc.turn_username,
                        "credential": settings.webrtc.turn_password
                    }
                    for url in settings.webrtc.turn_servers
                ]
            }
        )
        
    except ValueError as e:
        raise HTTPException(status_code=429, detail=str(e))
    except Exception as e:
        logger.error(f"Create session error: {e}")
        raise HTTPException(status_code=500, detail="Failed to create session")


@router.get("/sessions/{session_id}", response_model=SessionResponse)
async def get_session(session_id: str):
    """Get session information"""
    session = await session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return SessionResponse(
        id=session.id,
        user_id=session.user_id,
        status=session.status,
        created_at=session.created_at
    )


@router.post("/sessions/{session_id}/start")
async def start_session(session_id: str):
    """Start a session"""
    session = await session_manager.start_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Create pipeline context
    pipeline.create_context(session_id)
    
    return {"status": "started", "session_id": session_id}


@router.post("/sessions/{session_id}/stop")
async def stop_session(session_id: str):
    """Stop a session"""
    session = await session_manager.close_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Cleanup pipeline context
    await pipeline.cancel(session_id)
    
    return {"status": "stopped", "session_id": session_id}


@router.post("/sessions/{session_id}/interrupt")
async def interrupt_session(session_id: str):
    """Interrupt current AI response"""
    session = await session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    await pipeline.interrupt(session_id)
    
    return {"status": "interrupted", "session_id": session_id}


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a session"""
    session = await session_manager.close_session(session_id, reason="user_deleted")
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    await pipeline.cancel(session_id)
    
    return {"status": "deleted", "session_id": session_id}


@router.post("/sessions/{session_id}/clear-context")
async def clear_session_context(session_id: str):
    """Clear conversation context"""
    session = await session_manager.clear_context(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return {"status": "cleared", "session_id": session_id}


# ==================== WebRTC Signaling APIs ====================

@router.post("/sessions/{session_id}/webrtc/offer")
async def webrtc_offer(session_id: str, offer: WebRTCOffer):
    """Handle WebRTC offer from client"""
    session = await session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    try:
        # Create WebRTC connection
        async def on_audio(conn_id: str, audio_data: bytes, sample_rate: int):
            # Process audio through pipeline
            pass  # Handled via WebSocket
        
        conn_id = await webrtc_service.create_connection(
            session_id,
            on_audio=on_audio
        )
        
        # Handle offer and create answer
        answer_sdp = await webrtc_service.handle_offer(conn_id, offer.sdp)
        
        if not answer_sdp:
            raise HTTPException(status_code=500, detail="Failed to create answer")
        
        return WebRTCAnswer(sdp=answer_sdp, type="answer")
        
    except Exception as e:
        logger.error(f"WebRTC offer error: {e}")
        raise HTTPException(status_code=500, detail="WebRTC signaling failed")


class ICECandidateRequest(BaseModel):
    candidate: str
    sdpMid: Optional[str] = None
    sdpMLineIndex: Optional[int] = None


@router.post("/sessions/{session_id}/webrtc/ice-candidate")
async def add_ice_candidate(session_id: str, candidate: ICECandidateRequest):
    """Add ICE candidate"""
    session = await session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Get connection for this session
    connections = webrtc_service.get_session_connections(session_id)
    if not connections:
        raise HTTPException(status_code=400, detail="No WebRTC connection found")
    
    success = await webrtc_service.add_ice_candidate(
        connections[0].id,
        candidate.candidate,
        candidate.sdpMid,
        candidate.sdpMLineIndex
    )
    
    if not success:
        raise HTTPException(status_code=500, detail="Failed to add ICE candidate")
    
    return {"status": "added"}


# ==================== Stream Authentication APIs ====================

@router.post("/streams/auth", response_model=StreamAuthResponse)
async def authenticate_stream(request: StreamAuthRequest):
    """Authenticate stream access (called by SRS)"""
    response = await stream_service.authenticate_stream(request)
    return response


@router.get("/streams/{stream_id}")
async def get_stream_info(stream_id: str):
    """Get stream information"""
    stream = await stream_service.get_stream(stream_id)
    if not stream:
        raise HTTPException(status_code=404, detail="Stream not found")
    
    return stream


# ==================== Text Chat API ====================

class TextChatRequest(BaseModel):
    text: str


@router.post("/sessions/{session_id}/chat")
async def text_chat(session_id: str, request: TextChatRequest):
    """Send text message and get streaming response"""
    session = await session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    async def generate():
        async for output in pipeline.process_text_input(session_id, request.text):
            if output.type == "llm_token":
                yield f"data: {json.dumps({'type': 'text', 'data': output.data})}\n\n"
            elif output.type == "audio":
                # Base64 encode audio for SSE
                import base64
                audio_b64 = base64.b64encode(output.data).decode()
                yield f"data: {json.dumps({'type': 'audio', 'data': audio_b64})}\n\n"
            elif output.type == "lipsync":
                yield f"data: {json.dumps({'type': 'lipsync', 'data': output.data.__dict__})}\n\n"
            elif output.type == "status":
                yield f"data: {json.dumps({'type': 'status', 'data': output.data})}\n\n"
            elif output.type == "error":
                yield f"data: {json.dumps({'type': 'error', 'data': output.data})}\n\n"
        
        yield "data: [DONE]\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


# ==================== TTS API ====================

class TTSRequest(BaseModel):
    text: str
    voice: Optional[str] = None
    rate: Optional[str] = None
    pitch: Optional[str] = None


@router.post("/tts/synthesize")
async def synthesize_speech(request: TTSRequest):
    """Synthesize speech from text"""
    result = await tts_service.synthesize(
        request.text,
        voice=request.voice,
        rate=request.rate,
        pitch=request.pitch
    )
    
    if not result.audio_data:
        raise HTTPException(status_code=500, detail="TTS synthesis failed")
    
    return Response(
        content=result.audio_data,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": "attachment; filename=speech.mp3",
            "X-Audio-Duration": str(result.duration)
        }
    )


@router.post("/tts/stream")
async def stream_speech(request: TTSRequest):
    """Stream synthesized speech"""
    async def generate():
        async for chunk in tts_service.synthesize_stream(
            request.text,
            voice=request.voice,
            rate=request.rate,
            pitch=request.pitch
        ):
            yield chunk
    
    return StreamingResponse(
        generate(),
        media_type="audio/mpeg"
    )


@router.get("/tts/voices")
async def list_voices():
    """List available TTS voices"""
    voices = await tts_service.list_voices()
    return {"voices": voices}


# ==================== Health and Status APIs ====================

@router.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "services": {
            "session_manager": session_manager._initialized,
            "pipeline": pipeline._initialized
        }
    }


@router.get("/stats")
async def get_stats():
    """Get system statistics"""
    active_sessions = await session_manager.get_active_sessions()
    
    return {
        "active_sessions": len(active_sessions),
        "total_connections": len(webrtc_service._connections)
    }
