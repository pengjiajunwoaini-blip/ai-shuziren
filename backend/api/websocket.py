"""
WebSocket API for AI Digital Human System
Real-time bidirectional communication for voice interaction
"""

import asyncio
import json
import base64
import time
from typing import Optional, Dict, Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from loguru import logger

from config import settings
from models.session import SessionStatus
from services.session_manager import session_manager
from services.asr_service import asr_service, AudioChunk
from services.pipeline import pipeline, PipelineOutput


websocket_router = APIRouter()


class ConnectionManager:
    """Manage WebSocket connections"""
    
    def __init__(self):
        self._connections: Dict[str, WebSocket] = {}
        self._audio_queues: Dict[str, asyncio.Queue] = {}
    
    async def connect(self, session_id: str, websocket: WebSocket):
        """Accept and register connection"""
        await websocket.accept()
        self._connections[session_id] = websocket
        self._audio_queues[session_id] = asyncio.Queue()
        logger.info(f"WebSocket connected: {session_id}")
    
    def disconnect(self, session_id: str):
        """Remove connection"""
        self._connections.pop(session_id, None)
        self._audio_queues.pop(session_id, None)
        logger.info(f"WebSocket disconnected: {session_id}")
    
    def get_connection(self, session_id: str) -> Optional[WebSocket]:
        """Get connection by session ID"""
        return self._connections.get(session_id)
    
    def get_audio_queue(self, session_id: str) -> Optional[asyncio.Queue]:
        """Get audio queue for session"""
        return self._audio_queues.get(session_id)
    
    async def send_json(self, session_id: str, data: Dict[str, Any]):
        """Send JSON message to client"""
        websocket = self._connections.get(session_id)
        if websocket:
            try:
                await websocket.send_json(data)
            except Exception as e:
                logger.error(f"Send error: {e}")
    
    async def send_binary(self, session_id: str, data: bytes):
        """Send binary data to client"""
        websocket = self._connections.get(session_id)
        if websocket:
            try:
                await websocket.send_bytes(data)
            except Exception as e:
                logger.error(f"Send binary error: {e}")
    
    async def broadcast(self, data: Dict[str, Any]):
        """Broadcast to all connections"""
        for session_id in list(self._connections.keys()):
            await self.send_json(session_id, data)


manager = ConnectionManager()


@websocket_router.websocket("/ws/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: str,
    token: Optional[str] = Query(None)
):
    """
    Main WebSocket endpoint for real-time interaction
    
    Message Types (Client -> Server):
    - audio: Base64 encoded audio data
    - control: Control commands (start, stop, interrupt)
    - text: Text input
    - ping: Keep-alive
    
    Message Types (Server -> Client):
    - asr_partial: Partial ASR result
    - asr_final: Final ASR result
    - llm_token: LLM token
    - audio: Base64 encoded audio data
    - lipsync: Lip sync frame data
    - status: Status update
    - error: Error message
    - pong: Keep-alive response
    """
    
    # Validate session
    session = await session_manager.get_session(session_id)
    if not session:
        await websocket.close(code=4004, reason="Session not found")
        return
    
    # Accept connection
    await manager.connect(session_id, websocket)
    
    # Create pipeline context
    ctx = pipeline.create_context(session_id)
    
    # Audio processing task
    audio_task: Optional[asyncio.Task] = None
    
    try:
        # Update session status
        await session_manager.update_session(
            session_id,
            SessionStatus.ACTIVE
        )
        
        # Send connected confirmation
        await manager.send_json(session_id, {
            "type": "connected",
            "session_id": session_id,
            "timestamp": time.time()
        })
        
        while True:
            try:
                # Receive message with timeout for keep-alive
                data = await asyncio.wait_for(
                    websocket.receive(),
                    timeout=60.0
                )
                
                if "text" in data:
                    message = json.loads(data["text"])
                    await handle_text_message(session_id, message, manager)
                    
                elif "bytes" in data:
                    await handle_binary_message(session_id, data["bytes"], manager)
                    
            except asyncio.TimeoutError:
                # Send ping to keep connection alive
                await manager.send_json(session_id, {"type": "ping"})
                continue
                
    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {session_id}")
        
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await manager.send_json(session_id, {
            "type": "error",
            "error": str(e)
        })
        
    finally:
        # Cleanup
        manager.disconnect(session_id)
        await pipeline.cancel(session_id)
        
        # Update session status
        await session_manager.update_session(
            session_id,
            SessionStatus.CLOSED
        )


async def handle_text_message(
    session_id: str,
    message: Dict[str, Any],
    manager: ConnectionManager
):
    """Handle text/JSON message from client"""
    msg_type = message.get("type")
    
    if msg_type == "ping":
        await manager.send_json(session_id, {"type": "pong"})
        
    elif msg_type == "audio":
        # Decode base64 audio
        audio_b64 = message.get("data")
        if audio_b64:
            audio_data = base64.b64decode(audio_b64)
            sample_rate = message.get("sample_rate", 16000)
            
            queue = manager.get_audio_queue(session_id)
            if queue:
                await queue.put(AudioChunk(
                    data=audio_data,
                    timestamp=time.time(),
                    sample_rate=sample_rate,
                    channels=1
                ))
    
    elif msg_type == "audio_start":
        # Start audio processing
        asyncio.create_task(process_audio_stream(session_id, manager))
        await manager.send_json(session_id, {
            "type": "status",
            "status": "listening"
        })
        
    elif msg_type == "audio_end":
        # Signal end of audio
        queue = manager.get_audio_queue(session_id)
        if queue:
            await queue.put(None)  # End signal
        
    elif msg_type == "text":
        # Process text input
        text = message.get("data", "")
        if text:
            asyncio.create_task(process_text_input(session_id, text, manager))
            
    elif msg_type == "interrupt":
        # Interrupt current processing
        await pipeline.interrupt(session_id)
        await manager.send_json(session_id, {
            "type": "status",
            "status": "interrupted"
        })
        
    elif msg_type == "control":
        action = message.get("action")
        if action == "start":
            await session_manager.start_session(session_id)
        elif action == "stop":
            await session_manager.close_session(session_id)
        elif action == "clear_context":
            await session_manager.clear_context(session_id)
            
    else:
        logger.warning(f"Unknown message type: {msg_type}")


async def handle_binary_message(
    session_id: str,
    data: bytes,
    manager: ConnectionManager
):
    """Handle binary audio data from client"""
    queue = manager.get_audio_queue(session_id)
    if queue:
        await queue.put(AudioChunk(
            data=data,
            timestamp=time.time(),
            sample_rate=16000,
            channels=1
        ))


async def process_audio_stream(session_id: str, manager: ConnectionManager):
    """Process audio stream through pipeline"""
    queue = manager.get_audio_queue(session_id)
    if not queue:
        return
    
    async def audio_generator():
        """Generate audio chunks from queue"""
        while True:
            chunk = await queue.get()
            if chunk is None:
                break
            yield chunk
    
    try:
        async for output in pipeline.process_audio_stream(
            session_id,
            audio_generator()
        ):
            await send_pipeline_output(session_id, output, manager)
            
    except Exception as e:
        logger.error(f"Audio processing error: {e}")
        await manager.send_json(session_id, {
            "type": "error",
            "error": str(e)
        })


async def process_text_input(
    session_id: str,
    text: str,
    manager: ConnectionManager
):
    """Process text input through pipeline"""
    try:
        async for output in pipeline.process_text_input(session_id, text):
            await send_pipeline_output(session_id, output, manager)
            
    except Exception as e:
        logger.error(f"Text processing error: {e}")
        await manager.send_json(session_id, {
            "type": "error",
            "error": str(e)
        })


async def send_pipeline_output(
    session_id: str,
    output: PipelineOutput,
    manager: ConnectionManager
):
    """Send pipeline output to client"""
    if output.type == "asr_partial":
        await manager.send_json(session_id, {
            "type": "asr_partial",
            "text": output.data,
            "timestamp": output.timestamp
        })
        
    elif output.type == "asr_final":
        await manager.send_json(session_id, {
            "type": "asr_final",
            "text": output.data,
            "timestamp": output.timestamp
        })
        
    elif output.type == "llm_token":
        await manager.send_json(session_id, {
            "type": "llm_token",
            "token": output.data,
            "timestamp": output.timestamp
        })
        
    elif output.type == "audio":
        # Send binary audio
        await manager.send_binary(session_id, output.data)
        
    elif output.type == "lipsync":
        frame = output.data
        await manager.send_json(session_id, {
            "type": "lipsync",
            "frame": {
                "timestamp": frame.timestamp,
                "viseme": frame.viseme,
                "weight": frame.weight,
                "mouth_open": frame.mouth_open,
                "mouth_wide": frame.mouth_wide
            }
        })
        
    elif output.type == "status":
        await manager.send_json(session_id, {
            "type": "status",
            **output.data
        })
        
    elif output.type == "error":
        await manager.send_json(session_id, {
            "type": "error",
            "error": output.data
        })


# Stream notification endpoint for SRS callbacks
@websocket_router.websocket("/ws/stream/{stream_id}")
async def stream_websocket(
    websocket: WebSocket,
    stream_id: str
):
    """WebSocket for stream notifications"""
    await websocket.accept()
    
    try:
        while True:
            data = await websocket.receive_json()
            # Handle SRS callbacks
            event_type = data.get("action")
            
            if event_type in ["on_publish", "on_unpublish", "on_play", "on_stop"]:
                logger.info(f"Stream event: {event_type} for {stream_id}")
                
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"Stream WebSocket error: {e}")
