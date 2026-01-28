"""
Message models for AI Digital Human System
"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum
import uuid


class MessageType(str, Enum):
    """Message type enumeration"""
    TEXT = "text"
    AUDIO = "audio"
    SYSTEM = "system"
    ERROR = "error"
    CONTROL = "control"
    STATUS = "status"


class MessageRole(str, Enum):
    """Message role enumeration"""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class Message(BaseModel):
    """Message model"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    type: MessageType = Field(default=MessageType.TEXT)
    role: MessageRole = Field(default=MessageRole.USER)
    content: str
    
    # Audio-related fields
    audio_duration: Optional[float] = None
    audio_format: Optional[str] = None
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    processed_at: Optional[datetime] = None
    
    # Processing metadata
    asr_result: Optional[Dict[str, Any]] = None
    llm_result: Optional[Dict[str, Any]] = None
    tts_result: Optional[Dict[str, Any]] = None
    
    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        use_enum_values = True


class ASRResult(BaseModel):
    """ASR processing result"""
    text: str
    language: str
    confidence: float
    segments: List[Dict[str, Any]] = Field(default_factory=list)
    word_timestamps: Optional[List[Dict[str, Any]]] = None
    processing_time: float = 0.0
    is_final: bool = True


class LLMResult(BaseModel):
    """LLM processing result"""
    text: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    processing_time: float = 0.0
    finish_reason: Optional[str] = None


class TTSResult(BaseModel):
    """TTS processing result"""
    audio_data: Optional[bytes] = None
    audio_url: Optional[str] = None
    duration: float = 0.0
    format: str = "mp3"
    sample_rate: int = 16000
    processing_time: float = 0.0


class LipSyncFrame(BaseModel):
    """Single lip sync frame"""
    timestamp: float
    viseme: str
    weight: float
    mouth_open: float = 0.0
    mouth_wide: float = 0.0
    
    
class LipSyncResult(BaseModel):
    """Lip sync processing result"""
    frames: List[LipSyncFrame] = Field(default_factory=list)
    duration: float = 0.0
    fps: int = 30
    processing_time: float = 0.0


class StreamMessage(BaseModel):
    """WebSocket stream message"""
    type: str
    session_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    data: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        use_enum_values = True


class ControlMessage(BaseModel):
    """Control message for session management"""
    action: str  # start, stop, pause, resume, interrupt
    session_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    params: Dict[str, Any] = Field(default_factory=dict)
