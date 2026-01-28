"""
Stream Service for AI Digital Human System
Manages SRS media server integration for stream routing
"""

import asyncio
import aiohttp
import time
import uuid
import hmac
import hashlib
from typing import Optional, Dict, Any, List
from loguru import logger

from config import settings
from models.stream import (
    StreamInfo, StreamStatus, StreamType, StreamConfig,
    StreamAuthRequest, StreamAuthResponse, StreamEvent
)


class StreamService:
    """
    Stream Service
    Manages SRS media server integration for upstream and downstream
    """
    
    def __init__(self):
        self._streams: Dict[str, StreamInfo] = {}
        self._http_client: Optional[aiohttp.ClientSession] = None
        self._initialized = False
        
    async def initialize(self):
        """Initialize stream service"""
        if self._initialized:
            return
            
        try:
            self._http_client = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
            
            # Test SRS connection
            if await self._check_srs_health():
                logger.info("SRS connection established")
            else:
                logger.warning("SRS not available, running in standalone mode")
            
            self._initialized = True
            logger.info("Stream service initialized")
            
        except Exception as e:
            logger.error(f"Stream service initialization failed: {e}")
            self._initialized = True  # Allow fallback mode
    
    async def shutdown(self):
        """Shutdown stream service"""
        logger.info("Shutting down stream service")
        
        # Close all streams
        for stream_id in list(self._streams.keys()):
            await self.close_stream(stream_id)
        
        if self._http_client:
            await self._http_client.close()
        
        self._initialized = False
    
    async def _check_srs_health(self) -> bool:
        """Check SRS server health"""
        try:
            url = f"http://{settings.srs.host}:{settings.srs.http_port}/api/v1/versions"
            async with self._http_client.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info(f"SRS version: {data.get('data', {}).get('version', 'unknown')}")
                    return True
        except Exception as e:
            logger.warning(f"SRS health check failed: {e}")
        return False
    
    async def create_stream(
        self,
        session_id: str,
        stream_type: StreamType,
        user_id: Optional[str] = None,
        config: Optional[StreamConfig] = None
    ) -> StreamInfo:
        """Create a new stream"""
        stream_key = self._generate_stream_key(session_id, stream_type)
        
        stream = StreamInfo(
            session_id=session_id,
            user_id=user_id,
            stream_type=stream_type,
            stream_key=stream_key,
            config=config or StreamConfig()
        )
        
        # Generate SRS URLs
        stream.rtmp_url = self._build_rtmp_url(stream_key, stream_type)
        stream.webrtc_url = self._build_webrtc_url(stream_key, stream_type)
        stream.hls_url = self._build_hls_url(stream_key, stream_type)
        
        self._streams[stream.id] = stream
        
        logger.info(f"Stream created: {stream.id}, type: {stream_type}, session: {session_id}")
        return stream
    
    async def authenticate_stream(
        self,
        request: StreamAuthRequest
    ) -> StreamAuthResponse:
        """Authenticate stream access"""
        # Verify token if provided
        if request.token:
            if not self._verify_token(request.token, request.session_id):
                return StreamAuthResponse(
                    authorized=False,
                    error="Invalid token"
                )
        
        # Check stream key
        if not self._verify_stream_key(request.stream_key, request.session_id, request.stream_type):
            return StreamAuthResponse(
                authorized=False,
                error="Invalid stream key"
            )
        
        # Create or get stream
        stream = await self._get_or_create_stream(
            request.session_id,
            request.stream_type
        )
        
        return StreamAuthResponse(
            authorized=True,
            stream_id=stream.id,
            rtmp_url=stream.rtmp_url,
            webrtc_url=stream.webrtc_url
        )
    
    async def get_stream(self, stream_id: str) -> Optional[StreamInfo]:
        """Get stream by ID"""
        return self._streams.get(stream_id)
    
    async def get_session_streams(self, session_id: str) -> List[StreamInfo]:
        """Get all streams for a session"""
        return [s for s in self._streams.values() if s.session_id == session_id]
    
    async def update_stream_status(
        self,
        stream_id: str,
        status: StreamStatus
    ) -> Optional[StreamInfo]:
        """Update stream status"""
        stream = self._streams.get(stream_id)
        if not stream:
            return None
        
        stream.status = status
        stream.updated_at = time.time()
        
        if status == StreamStatus.ACTIVE and not stream.started_at:
            stream.started_at = time.time()
        elif status == StreamStatus.CLOSED:
            stream.ended_at = time.time()
        
        return stream
    
    async def update_stream_stats(
        self,
        stream_id: str,
        stats: Dict[str, Any]
    ) -> Optional[StreamInfo]:
        """Update stream statistics"""
        stream = self._streams.get(stream_id)
        if not stream:
            return None
        
        stream.stats.update(stats)
        stream.updated_at = time.time()
        
        return stream
    
    async def close_stream(self, stream_id: str):
        """Close a stream"""
        stream = self._streams.pop(stream_id, None)
        if not stream:
            return
        
        stream.status = StreamStatus.CLOSED
        stream.ended_at = time.time()
        
        # Notify SRS to close stream
        await self._notify_srs_close(stream)
        
        logger.info(f"Stream closed: {stream_id}")
    
    async def get_srs_stream_info(self, stream_key: str) -> Optional[Dict[str, Any]]:
        """Get stream info from SRS"""
        try:
            url = f"http://{settings.srs.host}:{settings.srs.http_port}/api/v1/streams/"
            async with self._http_client.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    streams = data.get("streams", [])
                    for stream in streams:
                        if stream.get("name") == stream_key:
                            return stream
        except Exception as e:
            logger.error(f"Get SRS stream info error: {e}")
        return None
    
    async def get_srs_clients(self) -> List[Dict[str, Any]]:
        """Get connected clients from SRS"""
        try:
            url = f"http://{settings.srs.host}:{settings.srs.http_port}/api/v1/clients/"
            async with self._http_client.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("clients", [])
        except Exception as e:
            logger.error(f"Get SRS clients error: {e}")
        return []
    
    async def kick_client(self, client_id: str) -> bool:
        """Kick a client from SRS"""
        try:
            url = f"http://{settings.srs.host}:{settings.srs.http_port}/api/v1/clients/{client_id}"
            async with self._http_client.delete(url) as response:
                return response.status == 200
        except Exception as e:
            logger.error(f"Kick client error: {e}")
        return False
    
    # Private methods
    
    def _generate_stream_key(
        self,
        session_id: str,
        stream_type: StreamType
    ) -> str:
        """Generate unique stream key"""
        prefix = "up" if stream_type == StreamType.UPSTREAM else "down"
        return f"{prefix}_{session_id}_{uuid.uuid4().hex[:8]}"
    
    def _build_rtmp_url(self, stream_key: str, stream_type: StreamType) -> str:
        """Build RTMP URL"""
        app = "live" if stream_type == StreamType.UPSTREAM else "output"
        return f"rtmp://{settings.srs.host}:{settings.srs.rtmp_port}/{app}/{stream_key}"
    
    def _build_webrtc_url(self, stream_key: str, stream_type: StreamType) -> str:
        """Build WebRTC URL"""
        app = "live" if stream_type == StreamType.UPSTREAM else "output"
        action = "publish" if stream_type == StreamType.UPSTREAM else "play"
        return f"webrtc://{settings.srs.host}:{settings.srs.webrtc_port}/{app}/{stream_key}?{action}"
    
    def _build_hls_url(self, stream_key: str, stream_type: StreamType) -> str:
        """Build HLS URL"""
        app = "live" if stream_type == StreamType.UPSTREAM else "output"
        return f"http://{settings.srs.host}:{settings.srs.http_port}/{app}/{stream_key}.m3u8"
    
    def _verify_token(self, token: str, session_id: str) -> bool:
        """Verify stream authentication token"""
        if not settings.srs.api_secret:
            return True  # No secret configured
        
        expected = hmac.new(
            settings.srs.api_secret.encode(),
            session_id.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(token, expected)
    
    def _verify_stream_key(
        self,
        stream_key: str,
        session_id: str,
        stream_type: StreamType
    ) -> bool:
        """Verify stream key format"""
        prefix = "up" if stream_type == StreamType.UPSTREAM else "down"
        return stream_key.startswith(f"{prefix}_{session_id}")
    
    async def _get_or_create_stream(
        self,
        session_id: str,
        stream_type: StreamType
    ) -> StreamInfo:
        """Get existing or create new stream"""
        # Look for existing stream
        for stream in self._streams.values():
            if stream.session_id == session_id and stream.stream_type == stream_type:
                return stream
        
        # Create new stream
        return await self.create_stream(session_id, stream_type)
    
    async def _notify_srs_close(self, stream: StreamInfo):
        """Notify SRS to close stream"""
        try:
            # Get client ID for this stream
            clients = await self.get_srs_clients()
            for client in clients:
                if stream.stream_key in client.get("url", ""):
                    await self.kick_client(client.get("id"))
        except Exception as e:
            logger.error(f"Notify SRS close error: {e}")
    
    def generate_auth_token(self, session_id: str) -> str:
        """Generate authentication token for stream"""
        if not settings.srs.api_secret:
            return ""
        
        return hmac.new(
            settings.srs.api_secret.encode(),
            session_id.encode(),
            hashlib.sha256
        ).hexdigest()


# Singleton instance
stream_service = StreamService()
