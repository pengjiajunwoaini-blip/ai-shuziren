"""
AI Digital Human System - Configuration Settings
Commercial-grade configuration management with environment validation
"""

from pydantic_settings import BaseSettings
from pydantic import Field, validator
from typing import Optional, List
from functools import lru_cache
import os


class ServerSettings(BaseSettings):
    """Server configuration"""
    host: str = Field(default="0.0.0.0", description="Server host")
    port: int = Field(default=8000, description="Server port")
    workers: int = Field(default=4, description="Number of worker processes")
    debug: bool = Field(default=False, description="Debug mode")
    api_prefix: str = Field(default="/api/v1", description="API prefix")
    cors_origins: List[str] = Field(
        default=["*"],
        description="CORS allowed origins"
    )


class WebRTCSettings(BaseSettings):
    """WebRTC configuration"""
    stun_servers: List[str] = Field(
        default=["stun:stun.l.google.com:19302"],
        description="STUN servers"
    )
    turn_servers: List[str] = Field(
        default=[],
        description="TURN servers"
    )
    turn_username: Optional[str] = None
    turn_password: Optional[str] = None
    ice_candidate_timeout: int = Field(default=30, description="ICE timeout in seconds")


class SRSSettings(BaseSettings):
    """SRS Media Server configuration"""
    host: str = Field(default="localhost", description="SRS server host")
    rtmp_port: int = Field(default=1935, description="RTMP port")
    http_port: int = Field(default=8080, description="HTTP API port")
    webrtc_port: int = Field(default=8000, description="WebRTC port")
    api_secret: Optional[str] = Field(default=None, description="SRS API secret")
    stream_auth_enabled: bool = Field(default=True, description="Enable stream authentication")


class ASRSettings(BaseSettings):
    """ASR (Speech Recognition) configuration"""
    model_name: str = Field(default="large-v3", description="Whisper model name")
    model_path: Optional[str] = Field(default=None, description="Custom model path")
    language: str = Field(default="zh", description="Default language")
    device: str = Field(default="cuda", description="Compute device (cuda/cpu)")
    compute_type: str = Field(default="float16", description="Compute type")
    vad_threshold: float = Field(default=0.5, description="VAD threshold")
    vad_min_silence_duration: float = Field(default=0.5, description="Min silence duration")
    chunk_duration: float = Field(default=0.5, description="Audio chunk duration in seconds")
    sample_rate: int = Field(default=16000, description="Audio sample rate")


class LLMSettings(BaseSettings):
    """LLM configuration"""
    provider: str = Field(default="openai", description="LLM provider")
    model_name: str = Field(default="gpt-4-turbo-preview", description="Model name")
    api_key: Optional[str] = Field(default=None, description="API key")
    api_base: Optional[str] = Field(default=None, description="Custom API base URL")
    max_tokens: int = Field(default=2048, description="Max response tokens")
    temperature: float = Field(default=0.7, description="Temperature")
    top_p: float = Field(default=0.9, description="Top P")
    stream: bool = Field(default=True, description="Enable streaming")
    timeout: int = Field(default=60, description="Request timeout")
    context_window: int = Field(default=8192, description="Context window size")
    system_prompt: str = Field(
        default="你是一个友好的AI数字人助手，专业、有礼貌地回答用户问题。",
        description="System prompt"
    )


class TTSSettings(BaseSettings):
    """TTS (Text-to-Speech) configuration"""
    provider: str = Field(default="edge", description="TTS provider")
    voice: str = Field(default="zh-CN-XiaoxiaoNeural", description="Voice name")
    api_key: Optional[str] = Field(default=None, description="API key")
    rate: str = Field(default="+0%", description="Speech rate")
    pitch: str = Field(default="+0Hz", description="Speech pitch")
    volume: str = Field(default="+0%", description="Volume")
    output_format: str = Field(default="audio-16khz-32kbitrate-mono-mp3", description="Output format")
    sample_rate: int = Field(default=16000, description="Audio sample rate")
    chunk_size: int = Field(default=4096, description="Streaming chunk size")


class LipSyncSettings(BaseSettings):
    """Lip Sync configuration"""
    model_path: Optional[str] = Field(default=None, description="Lip sync model path")
    fps: int = Field(default=30, description="Output FPS")
    viseme_mapping: str = Field(default="standard", description="Viseme mapping type")
    smoothing_factor: float = Field(default=0.3, description="Animation smoothing")


class SessionSettings(BaseSettings):
    """Session management configuration"""
    max_duration: int = Field(default=3600, description="Max session duration in seconds")
    idle_timeout: int = Field(default=300, description="Idle timeout in seconds")
    max_concurrent_sessions: int = Field(default=1000, description="Max concurrent sessions")
    context_max_turns: int = Field(default=50, description="Max conversation turns to keep")


class RedisSettings(BaseSettings):
    """Redis configuration"""
    host: str = Field(default="localhost", description="Redis host")
    port: int = Field(default=6379, description="Redis port")
    password: Optional[str] = Field(default=None, description="Redis password")
    db: int = Field(default=0, description="Redis database")
    max_connections: int = Field(default=100, description="Max connections")
    session_prefix: str = Field(default="session:", description="Session key prefix")
    stream_prefix: str = Field(default="stream:", description="Stream key prefix")


class MongoDBSettings(BaseSettings):
    """MongoDB configuration"""
    uri: str = Field(
        default="mongodb://localhost:27017",
        description="MongoDB connection URI"
    )
    database: str = Field(default="digital_human", description="Database name")
    max_pool_size: int = Field(default=100, description="Max connection pool size")


class SecuritySettings(BaseSettings):
    """Security configuration"""
    jwt_secret: str = Field(default="your-secret-key-change-in-production", description="JWT secret")
    jwt_algorithm: str = Field(default="HS256", description="JWT algorithm")
    jwt_expire_minutes: int = Field(default=60, description="JWT expiration")
    api_key_header: str = Field(default="X-API-Key", description="API key header name")
    rate_limit_requests: int = Field(default=100, description="Rate limit requests per minute")
    rate_limit_window: int = Field(default=60, description="Rate limit window in seconds")


class MonitoringSettings(BaseSettings):
    """Monitoring and metrics configuration"""
    metrics_enabled: bool = Field(default=True, description="Enable metrics")
    metrics_port: int = Field(default=9090, description="Metrics port")
    tracing_enabled: bool = Field(default=True, description="Enable tracing")
    log_level: str = Field(default="INFO", description="Log level")
    log_format: str = Field(
        default="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        description="Log format"
    )


class Settings(BaseSettings):
    """Main settings aggregator"""
    
    # Environment
    environment: str = Field(default="development", description="Environment name")
    
    # Sub-settings
    server: ServerSettings = Field(default_factory=ServerSettings)
    webrtc: WebRTCSettings = Field(default_factory=WebRTCSettings)
    srs: SRSSettings = Field(default_factory=SRSSettings)
    asr: ASRSettings = Field(default_factory=ASRSettings)
    llm: LLMSettings = Field(default_factory=LLMSettings)
    tts: TTSSettings = Field(default_factory=TTSSettings)
    lipsync: LipSyncSettings = Field(default_factory=LipSyncSettings)
    session: SessionSettings = Field(default_factory=SessionSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    mongodb: MongoDBSettings = Field(default_factory=MongoDBSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    monitoring: MonitoringSettings = Field(default_factory=MonitoringSettings)

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        env_nested_delimiter = "__"
        case_sensitive = False

    @classmethod
    def from_yaml(cls, yaml_path: str) -> "Settings":
        """Load settings from YAML file"""
        import yaml
        with open(yaml_path, "r", encoding="utf-8") as f:
            config_dict = yaml.safe_load(f)
        return cls(**config_dict)


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


# Global settings instance
settings = get_settings()
