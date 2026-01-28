"""
Stream models for AI Digital Human System
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum
import uuid


class StreamStatus(str, Enum):
    """Stream status enumeration"""
    PENDING = "pending"
    CONNECTING = "connecting"
    ACTIVE = "active"
    PAUSED = "paused"
    RECONNECTING = "reconnecting"
    CLOSED = "closed"
    ERROR = "error"


class StreamType(str, Enum):
    """Stream type enumeration"""
    UPSTREAM = "upstream"      # User -> Server
    DOWNSTREAM = "downstream"  # Server -> User
    BIDIRECTIONAL = "bidirectional"


class StreamConfig(BaseModel):
    """Stream configuration"""
    # Video settings
    video_enabled: bool = True
    video_codec: str = "H264"
    video_width: int = 1280
    video_height: int = 720
    video_fps: int = 30
    video_bitrate: int = 2000000  # 2Mbps
    
    # Audio settings
    audio_enabled: bool = True
    audio_codec: str = "opus"
    audio_sample_rate: int = 16000
    audio_channels: int = 1
    audio_bitrate: int = 64000  # 64kbps
    
    # WebRTC settings
    enable_dtls: bool = True
    enable_ice: bool = True
    ice_transport_policy: str = "all"  # all, relay
    
    # Buffer settings
    jitter_buffer_delay: int = 100  # ms
    max_bitrate: int = 5000000  # 5Mbps
    
    # Quality settings
    enable_adaptive_bitrate: bool = True
    min_bitrate: int = 500000  # 500kbps


class StreamInfo(BaseModel):
    """Stream information model"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    user_id: Optional[str] = None
    
    # Stream identification
    stream_type: StreamType = Field(default=StreamType.UPSTREAM)
    stream_key: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # SRS stream identifiers
    srs_stream_id: Optional[str] = None
    rtmp_url: Optional[str] = None
    webrtc_url: Optional[str] = None
    hls_url: Optional[str] = None
    
    # Status
    status: StreamStatus = Field(default=StreamStatus.PENDING)
    
    # Configuration
    config: StreamConfig = Field(default_factory=StreamConfig)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    
    # Statistics
    stats: Dict[str, Any] = Field(default_factory=lambda: {
        "bytes_sent": 0,
        "bytes_received": 0,
        "packets_sent": 0,
        "packets_received": 0,
        "packets_lost": 0,
        "jitter": 0,
        "round_trip_time": 0,
        "bitrate": 0
    })
    
    # Quality metrics
    quality: Dict[str, Any] = Field(default_factory=lambda: {
        "video_quality": "good",
        "audio_quality": "good",
        "network_quality": "good",
        "latency_ms": 0
    })
    
    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        use_enum_values = True


class WebRTCOffer(BaseModel):
    """WebRTC SDP offer"""
    sdp: str
    type: str = "offer"


class WebRTCAnswer(BaseModel):
    """WebRTC SDP answer"""
    sdp: str
    type: str = "answer"


class ICECandidate(BaseModel):
    """ICE candidate"""
    candidate: str
    sdpMid: Optional[str] = None
    sdpMLineIndex: Optional[int] = None
    usernameFragment: Optional[str] = None


class StreamAuthRequest(BaseModel):
    """Stream authentication request"""
    session_id: str
    stream_key: str
    stream_type: StreamType
    token: Optional[str] = None


class StreamAuthResponse(BaseModel):
    """Stream authentication response"""
    authorized: bool
    stream_id: Optional[str] = None
    rtmp_url: Optional[str] = None
    webrtc_url: Optional[str] = None
    expires_at: Optional[datetime] = None
    error: Optional[str] = None


class StreamEvent(BaseModel):
    """Stream event notification"""
    event_type: str  # connected, disconnected, error, stats_update
    stream_id: str
    session_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    data: Dict[str, Any] = Field(default_factory=dict)
