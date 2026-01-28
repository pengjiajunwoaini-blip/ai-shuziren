"""
Session models for AI Digital Human System
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid


class SessionStatus(str, Enum):
    """Session status enumeration"""
    INITIALIZING = "initializing"
    CONNECTING = "connecting"
    ACTIVE = "active"
    PAUSED = "paused"
    INTERRUPTED = "interrupted"
    CLOSING = "closing"
    CLOSED = "closed"
    ERROR = "error"


class SessionCreate(BaseModel):
    """Model for creating a new session"""
    user_id: Optional[str] = None
    device_info: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None


class SessionUpdate(BaseModel):
    """Model for updating session"""
    status: Optional[SessionStatus] = None
    metadata: Optional[Dict[str, Any]] = None


class ConversationContext(BaseModel):
    """Conversation context for LLM"""
    messages: List[Dict[str, str]] = Field(default_factory=list)
    system_prompt: Optional[str] = None
    max_turns: int = Field(default=50)
    
    def add_message(self, role: str, content: str):
        """Add a message to context"""
        self.messages.append({
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat()
        })
        # Trim to max turns
        if len(self.messages) > self.max_turns * 2:
            self.messages = self.messages[-self.max_turns * 2:]
    
    def get_messages_for_llm(self) -> List[Dict[str, str]]:
        """Get messages formatted for LLM"""
        result = []
        if self.system_prompt:
            result.append({"role": "system", "content": self.system_prompt})
        for msg in self.messages:
            result.append({"role": msg["role"], "content": msg["content"]})
        return result
    
    def clear(self):
        """Clear conversation context"""
        self.messages = []


class StreamState(BaseModel):
    """Stream state information"""
    upstream_id: Optional[str] = None
    downstream_id: Optional[str] = None
    upstream_active: bool = False
    downstream_active: bool = False
    last_audio_timestamp: Optional[datetime] = None
    last_video_timestamp: Optional[datetime] = None


class Session(BaseModel):
    """Complete session model"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: Optional[str] = None
    status: SessionStatus = Field(default=SessionStatus.INITIALIZING)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    last_activity_at: datetime = Field(default_factory=datetime.utcnow)
    
    # Conversation context
    context: ConversationContext = Field(default_factory=ConversationContext)
    
    # Stream information
    stream_state: StreamState = Field(default_factory=StreamState)
    
    # Device and connection info
    device_info: Optional[Dict[str, Any]] = None
    connection_info: Optional[Dict[str, Any]] = None
    
    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    # Statistics
    stats: Dict[str, Any] = Field(default_factory=lambda: {
        "total_messages": 0,
        "user_messages": 0,
        "ai_messages": 0,
        "interruptions": 0,
        "total_audio_duration": 0,
        "total_response_time": 0
    })
    
    # Error tracking
    last_error: Optional[str] = None
    error_count: int = 0
    
    class Config:
        use_enum_values = True
    
    def update_activity(self):
        """Update last activity timestamp"""
        self.last_activity_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return self.model_dump()
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Session":
        """Create from dictionary"""
        return cls(**data)


class SessionResponse(BaseModel):
    """API response model for session"""
    id: str
    user_id: Optional[str]
    status: SessionStatus
    created_at: datetime
    stream_config: Optional[Dict[str, Any]] = None
    webrtc_config: Optional[Dict[str, Any]] = None
    
    class Config:
        use_enum_values = True
