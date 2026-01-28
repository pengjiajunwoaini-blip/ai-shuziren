"""
User models for AI Digital Human System
"""

from pydantic import BaseModel, Field, EmailStr
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum
import uuid


class UserRole(str, Enum):
    """User role enumeration"""
    GUEST = "guest"
    USER = "user"
    PREMIUM = "premium"
    ADMIN = "admin"


class UserCreate(BaseModel):
    """Model for creating a new user"""
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    device_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class UserUpdate(BaseModel):
    """Model for updating user"""
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    avatar_url: Optional[str] = None
    preferences: Optional[Dict[str, Any]] = None


class UserPreferences(BaseModel):
    """User preferences"""
    language: str = "zh-CN"
    voice: str = "zh-CN-XiaoxiaoNeural"
    speech_rate: float = 1.0
    auto_play: bool = True
    video_quality: str = "auto"
    noise_suppression: bool = True
    echo_cancellation: bool = True


class UserQuota(BaseModel):
    """User usage quota"""
    daily_interactions: int = 100
    monthly_interactions: int = 3000
    max_session_duration: int = 3600  # seconds
    concurrent_sessions: int = 1
    
    # Current usage
    used_today: int = 0
    used_this_month: int = 0
    last_reset_daily: datetime = Field(default_factory=datetime.utcnow)
    last_reset_monthly: datetime = Field(default_factory=datetime.utcnow)


class User(BaseModel):
    """User model"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    username: Optional[str] = None
    email: Optional[EmailStr] = None
    device_id: Optional[str] = None
    
    # Role and permissions
    role: UserRole = Field(default=UserRole.GUEST)
    is_active: bool = True
    is_verified: bool = False
    
    # Profile
    avatar_url: Optional[str] = None
    preferences: UserPreferences = Field(default_factory=UserPreferences)
    
    # Usage
    quota: UserQuota = Field(default_factory=UserQuota)
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_login_at: Optional[datetime] = None
    last_session_at: Optional[datetime] = None
    
    # Statistics
    stats: Dict[str, Any] = Field(default_factory=lambda: {
        "total_sessions": 0,
        "total_interactions": 0,
        "total_audio_minutes": 0
    })
    
    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        use_enum_values = True


class UserInDB(User):
    """User model for database storage"""
    hashed_password: Optional[str] = None
    api_key: Optional[str] = None
    refresh_token: Optional[str] = None


class UserSession(BaseModel):
    """User session tracking"""
    user_id: str
    session_id: str
    device_id: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime
    is_active: bool = True


class TokenPayload(BaseModel):
    """JWT token payload"""
    sub: str  # user_id
    exp: datetime
    iat: datetime = Field(default_factory=datetime.utcnow)
    type: str = "access"
    role: UserRole = Field(default=UserRole.GUEST)
    
    class Config:
        use_enum_values = True


class TokenResponse(BaseModel):
    """Token response"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_token: Optional[str] = None
    user: Optional[User] = None
