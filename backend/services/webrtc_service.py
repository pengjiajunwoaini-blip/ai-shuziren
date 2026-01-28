"""
WebRTC Service for AI Digital Human System
Handles WebRTC signaling and media streaming
"""

import asyncio
import json
import time
import uuid
from typing import Optional, Dict, Any, Callable, List
from dataclasses import dataclass, field
from loguru import logger

from config import settings


@dataclass
class PeerConnection:
    """WebRTC peer connection state"""
    id: str
    session_id: str
    pc: Any  # aiortc.RTCPeerConnection
    created_at: float = field(default_factory=time.time)
    state: str = "new"
    
    # Tracks
    audio_track: Any = None
    video_track: Any = None
    
    # Data channels
    data_channel: Any = None
    
    # Callbacks
    on_audio: Optional[Callable] = None
    on_video: Optional[Callable] = None
    on_message: Optional[Callable] = None
    on_close: Optional[Callable] = None


class WebRTCService:
    """
    WebRTC Service
    Manages WebRTC peer connections and media streams
    """
    
    def __init__(self):
        self._connections: Dict[str, PeerConnection] = {}
        self._initialized = False
        self._ice_servers = []
        
    async def initialize(self):
        """Initialize WebRTC service"""
        if self._initialized:
            return
            
        try:
            from aiortc import RTCConfiguration, RTCIceServer
            
            # Configure ICE servers
            self._ice_servers = []
            
            # STUN servers
            for stun_url in settings.webrtc.stun_servers:
                self._ice_servers.append(RTCIceServer(urls=stun_url))
            
            # TURN servers
            for turn_url in settings.webrtc.turn_servers:
                self._ice_servers.append(RTCIceServer(
                    urls=turn_url,
                    username=settings.webrtc.turn_username,
                    credential=settings.webrtc.turn_password
                ))
            
            self._initialized = True
            logger.info("WebRTC service initialized")
            
        except Exception as e:
            logger.error(f"WebRTC initialization failed: {e}")
            raise
    
    async def shutdown(self):
        """Shutdown WebRTC service"""
        logger.info("Shutting down WebRTC service")
        
        # Close all connections
        for conn_id in list(self._connections.keys()):
            await self.close_connection(conn_id)
        
        self._initialized = False
    
    async def create_connection(
        self,
        session_id: str,
        on_audio: Optional[Callable] = None,
        on_video: Optional[Callable] = None,
        on_message: Optional[Callable] = None,
        on_close: Optional[Callable] = None
    ) -> str:
        """Create a new peer connection"""
        from aiortc import RTCPeerConnection, RTCConfiguration
        
        # Create configuration
        config = RTCConfiguration(iceServers=self._ice_servers)
        
        # Create peer connection
        pc = RTCPeerConnection(configuration=config)
        
        conn_id = str(uuid.uuid4())
        
        connection = PeerConnection(
            id=conn_id,
            session_id=session_id,
            pc=pc,
            on_audio=on_audio,
            on_video=on_video,
            on_message=on_message,
            on_close=on_close
        )
        
        # Setup event handlers
        self._setup_handlers(connection)
        
        self._connections[conn_id] = connection
        
        logger.info(f"WebRTC connection created: {conn_id} for session {session_id}")
        return conn_id
    
    def _setup_handlers(self, connection: PeerConnection):
        """Setup WebRTC event handlers"""
        pc = connection.pc
        
        @pc.on("connectionstatechange")
        async def on_connectionstatechange():
            connection.state = pc.connectionState
            logger.info(f"Connection {connection.id} state: {pc.connectionState}")
            
            if pc.connectionState == "failed" or pc.connectionState == "closed":
                if connection.on_close:
                    await connection.on_close(connection.id)
        
        @pc.on("track")
        async def on_track(track):
            logger.info(f"Track received: {track.kind}")
            
            if track.kind == "audio":
                connection.audio_track = track
                if connection.on_audio:
                    asyncio.create_task(self._handle_audio_track(connection, track))
            
            elif track.kind == "video":
                connection.video_track = track
                if connection.on_video:
                    asyncio.create_task(self._handle_video_track(connection, track))
        
        @pc.on("datachannel")
        async def on_datachannel(channel):
            logger.info(f"Data channel received: {channel.label}")
            connection.data_channel = channel
            
            @channel.on("message")
            def on_message(message):
                if connection.on_message:
                    connection.on_message(connection.id, message)
        
        @pc.on("icecandidate")
        async def on_icecandidate(candidate):
            if candidate:
                logger.debug(f"ICE candidate: {candidate}")
    
    async def _handle_audio_track(self, connection: PeerConnection, track):
        """Handle incoming audio track"""
        from aiortc.contrib.media import MediaRecorder
        
        try:
            while True:
                frame = await track.recv()
                
                if connection.on_audio:
                    # Convert frame to bytes
                    audio_data = frame.to_ndarray().tobytes()
                    await connection.on_audio(connection.id, audio_data, frame.sample_rate)
                    
        except Exception as e:
            logger.error(f"Audio track error: {e}")
    
    async def _handle_video_track(self, connection: PeerConnection, track):
        """Handle incoming video track"""
        try:
            while True:
                frame = await track.recv()
                
                if connection.on_video:
                    await connection.on_video(connection.id, frame)
                    
        except Exception as e:
            logger.error(f"Video track error: {e}")
    
    async def handle_offer(
        self,
        conn_id: str,
        offer_sdp: str
    ) -> Optional[str]:
        """Handle WebRTC offer and generate answer"""
        from aiortc import RTCSessionDescription
        
        connection = self._connections.get(conn_id)
        if not connection:
            logger.error(f"Connection not found: {conn_id}")
            return None
        
        try:
            # Set remote description
            offer = RTCSessionDescription(sdp=offer_sdp, type="offer")
            await connection.pc.setRemoteDescription(offer)
            
            # Create answer
            answer = await connection.pc.createAnswer()
            await connection.pc.setLocalDescription(answer)
            
            logger.info(f"Answer created for connection {conn_id}")
            return connection.pc.localDescription.sdp
            
        except Exception as e:
            logger.error(f"Handle offer error: {e}")
            return None
    
    async def create_offer(self, conn_id: str) -> Optional[str]:
        """Create WebRTC offer"""
        connection = self._connections.get(conn_id)
        if not connection:
            return None
        
        try:
            offer = await connection.pc.createOffer()
            await connection.pc.setLocalDescription(offer)
            
            logger.info(f"Offer created for connection {conn_id}")
            return connection.pc.localDescription.sdp
            
        except Exception as e:
            logger.error(f"Create offer error: {e}")
            return None
    
    async def handle_answer(self, conn_id: str, answer_sdp: str) -> bool:
        """Handle WebRTC answer"""
        from aiortc import RTCSessionDescription
        
        connection = self._connections.get(conn_id)
        if not connection:
            return False
        
        try:
            answer = RTCSessionDescription(sdp=answer_sdp, type="answer")
            await connection.pc.setRemoteDescription(answer)
            
            logger.info(f"Answer handled for connection {conn_id}")
            return True
            
        except Exception as e:
            logger.error(f"Handle answer error: {e}")
            return False
    
    async def add_ice_candidate(
        self,
        conn_id: str,
        candidate: str,
        sdp_mid: Optional[str] = None,
        sdp_mline_index: Optional[int] = None
    ) -> bool:
        """Add ICE candidate"""
        from aiortc import RTCIceCandidate
        
        connection = self._connections.get(conn_id)
        if not connection:
            return False
        
        try:
            ice_candidate = RTCIceCandidate(
                candidate=candidate,
                sdpMid=sdp_mid,
                sdpMLineIndex=sdp_mline_index
            )
            await connection.pc.addIceCandidate(ice_candidate)
            
            return True
            
        except Exception as e:
            logger.error(f"Add ICE candidate error: {e}")
            return False
    
    async def add_audio_track(
        self,
        conn_id: str,
        audio_source
    ) -> bool:
        """Add audio track to connection"""
        connection = self._connections.get(conn_id)
        if not connection:
            return False
        
        try:
            connection.pc.addTrack(audio_source)
            return True
        except Exception as e:
            logger.error(f"Add audio track error: {e}")
            return False
    
    async def add_video_track(
        self,
        conn_id: str,
        video_source
    ) -> bool:
        """Add video track to connection"""
        connection = self._connections.get(conn_id)
        if not connection:
            return False
        
        try:
            connection.pc.addTrack(video_source)
            return True
        except Exception as e:
            logger.error(f"Add video track error: {e}")
            return False
    
    async def create_data_channel(
        self,
        conn_id: str,
        label: str = "data"
    ):
        """Create data channel"""
        connection = self._connections.get(conn_id)
        if not connection:
            return None
        
        try:
            channel = connection.pc.createDataChannel(label)
            connection.data_channel = channel
            
            @channel.on("open")
            def on_open():
                logger.info(f"Data channel opened: {label}")
            
            @channel.on("message")
            def on_message(message):
                if connection.on_message:
                    connection.on_message(conn_id, message)
            
            return channel
            
        except Exception as e:
            logger.error(f"Create data channel error: {e}")
            return None
    
    async def send_data(self, conn_id: str, data: Any) -> bool:
        """Send data through data channel"""
        connection = self._connections.get(conn_id)
        if not connection or not connection.data_channel:
            return False
        
        try:
            if isinstance(data, dict):
                data = json.dumps(data)
            connection.data_channel.send(data)
            return True
        except Exception as e:
            logger.error(f"Send data error: {e}")
            return False
    
    async def close_connection(self, conn_id: str):
        """Close peer connection"""
        connection = self._connections.pop(conn_id, None)
        if not connection:
            return
        
        try:
            await connection.pc.close()
            logger.info(f"Connection closed: {conn_id}")
        except Exception as e:
            logger.error(f"Close connection error: {e}")
    
    def get_connection(self, conn_id: str) -> Optional[PeerConnection]:
        """Get connection by ID"""
        return self._connections.get(conn_id)
    
    def get_session_connections(self, session_id: str) -> List[PeerConnection]:
        """Get all connections for a session"""
        return [c for c in self._connections.values() if c.session_id == session_id]
    
    def get_stats(self, conn_id: str) -> Dict[str, Any]:
        """Get connection statistics"""
        connection = self._connections.get(conn_id)
        if not connection:
            return {}
        
        return {
            "id": connection.id,
            "session_id": connection.session_id,
            "state": connection.state,
            "created_at": connection.created_at,
            "has_audio": connection.audio_track is not None,
            "has_video": connection.video_track is not None,
            "has_data_channel": connection.data_channel is not None
        }


# Audio stream source for WebRTC
class AudioStreamTrack:
    """Custom audio track for streaming TTS output"""
    
    def __init__(self, sample_rate: int = 16000):
        from aiortc.mediastreams import AudioStreamTrack as BaseAudioTrack
        
        self._track = BaseAudioTrack()
        self.sample_rate = sample_rate
        self._queue: asyncio.Queue = asyncio.Queue()
        self._running = True
    
    async def add_audio(self, audio_data: bytes):
        """Add audio data to stream"""
        await self._queue.put(audio_data)
    
    async def recv(self):
        """Receive next audio frame"""
        import numpy as np
        from av import AudioFrame
        
        if not self._running:
            raise StopAsyncIteration
        
        try:
            audio_data = await asyncio.wait_for(
                self._queue.get(),
                timeout=0.1
            )
            
            # Convert to AudioFrame
            samples = np.frombuffer(audio_data, dtype=np.int16)
            frame = AudioFrame.from_ndarray(
                samples.reshape(1, -1),
                format='s16',
                layout='mono'
            )
            frame.sample_rate = self.sample_rate
            
            return frame
            
        except asyncio.TimeoutError:
            # Return silence
            import numpy as np
            from av import AudioFrame
            
            silence = np.zeros((1, 960), dtype=np.int16)
            frame = AudioFrame.from_ndarray(silence, format='s16', layout='mono')
            frame.sample_rate = self.sample_rate
            return frame
    
    def stop(self):
        """Stop the track"""
        self._running = False


# Singleton instance
webrtc_service = WebRTCService()
