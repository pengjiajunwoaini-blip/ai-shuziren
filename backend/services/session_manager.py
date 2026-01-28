"""
Session Manager Service for AI Digital Human System
Handles session lifecycle, context management, and state tracking
"""

import asyncio
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List, Callable
from loguru import logger
import redis.asyncio as redis
from motor.motor_asyncio import AsyncIOMotorClient

from config import settings
from models.session import Session, SessionStatus, SessionCreate, SessionUpdate, ConversationContext


class SessionManager:
    """
    Session Manager Service
    Manages user sessions, conversation context, and session lifecycle
    """
    
    def __init__(self):
        self.redis_client: Optional[redis.Redis] = None
        self.mongo_client: Optional[AsyncIOMotorClient] = None
        self.mongo_db = None
        
        # Active sessions cache
        self._sessions: Dict[str, Session] = {}
        
        # Session event callbacks
        self._event_callbacks: Dict[str, List[Callable]] = {
            "created": [],
            "started": [],
            "updated": [],
            "closed": [],
            "error": [],
            "interrupted": []
        }
        
        # Background tasks
        self._cleanup_task: Optional[asyncio.Task] = None
        self._initialized = False
        
    async def initialize(self):
        """Initialize connections and start background tasks"""
        if self._initialized:
            return
            
        try:
            # Initialize Redis connection
            self.redis_client = redis.Redis(
                host=settings.redis.host,
                port=settings.redis.port,
                password=settings.redis.password,
                db=settings.redis.db,
                decode_responses=True,
                max_connections=settings.redis.max_connections
            )
            await self.redis_client.ping()
            logger.info("Redis connection established")
            
            # Initialize MongoDB connection
            self.mongo_client = AsyncIOMotorClient(
                settings.mongodb.uri,
                maxPoolSize=settings.mongodb.max_pool_size
            )
            self.mongo_db = self.mongo_client[settings.mongodb.database]
            
            # Create indexes
            await self._create_indexes()
            logger.info("MongoDB connection established")
            
            # Start cleanup task
            self._cleanup_task = asyncio.create_task(self._cleanup_expired_sessions())
            
            self._initialized = True
            logger.info("SessionManager initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize SessionManager: {e}")
            raise
    
    async def _create_indexes(self):
        """Create MongoDB indexes"""
        sessions_collection = self.mongo_db.sessions
        await sessions_collection.create_index("id", unique=True)
        await sessions_collection.create_index("user_id")
        await sessions_collection.create_index("status")
        await sessions_collection.create_index("created_at")
        await sessions_collection.create_index("last_activity_at")
        
    async def shutdown(self):
        """Shutdown and cleanup"""
        logger.info("Shutting down SessionManager...")
        
        # Cancel cleanup task
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        
        # Close all active sessions
        for session_id in list(self._sessions.keys()):
            await self.close_session(session_id, reason="shutdown")
        
        # Close connections
        if self.redis_client:
            await self.redis_client.close()
        if self.mongo_client:
            self.mongo_client.close()
            
        self._initialized = False
        logger.info("SessionManager shutdown complete")
    
    async def create_session(self, request: SessionCreate) -> Session:
        """Create a new session"""
        # Check concurrent session limit
        active_count = await self._get_active_session_count()
        if active_count >= settings.session.max_concurrent_sessions:
            raise ValueError("Maximum concurrent sessions reached")
        
        # Create session
        session = Session(
            user_id=request.user_id,
            device_info=request.device_info,
            metadata=request.metadata or {},
            context=ConversationContext(
                system_prompt=settings.llm.system_prompt,
                max_turns=settings.session.context_max_turns
            )
        )
        
        # Store in Redis cache
        await self._cache_session(session)
        
        # Store in MongoDB
        await self._persist_session(session)
        
        # Add to local cache
        self._sessions[session.id] = session
        
        # Trigger event
        await self._trigger_event("created", session)
        
        logger.info(f"Session created: {session.id}")
        return session
    
    async def get_session(self, session_id: str) -> Optional[Session]:
        """Get session by ID"""
        # Check local cache
        if session_id in self._sessions:
            return self._sessions[session_id]
        
        # Check Redis cache
        session = await self._get_cached_session(session_id)
        if session:
            self._sessions[session_id] = session
            return session
        
        # Load from MongoDB
        session = await self._load_session(session_id)
        if session:
            self._sessions[session_id] = session
            await self._cache_session(session)
            
        return session
    
    async def update_session(
        self,
        session_id: str,
        update: SessionUpdate
    ) -> Optional[Session]:
        """Update session"""
        session = await self.get_session(session_id)
        if not session:
            return None
        
        # Apply updates
        if update.status:
            session.status = update.status
        if update.metadata:
            session.metadata.update(update.metadata)
        
        session.updated_at = datetime.utcnow()
        
        # Update caches
        await self._cache_session(session)
        await self._persist_session(session)
        
        # Trigger event
        await self._trigger_event("updated", session)
        
        return session
    
    async def start_session(self, session_id: str) -> Optional[Session]:
        """Start a session"""
        session = await self.get_session(session_id)
        if not session:
            return None
        
        session.status = SessionStatus.ACTIVE
        session.started_at = datetime.utcnow()
        session.update_activity()
        
        await self._cache_session(session)
        await self._persist_session(session)
        
        await self._trigger_event("started", session)
        
        logger.info(f"Session started: {session_id}")
        return session
    
    async def close_session(
        self,
        session_id: str,
        reason: str = "user_request"
    ) -> Optional[Session]:
        """Close a session"""
        session = await self.get_session(session_id)
        if not session:
            return None
        
        session.status = SessionStatus.CLOSED
        session.ended_at = datetime.utcnow()
        session.metadata["close_reason"] = reason
        
        # Update storage
        await self._cache_session(session)
        await self._persist_session(session)
        
        # Remove from local cache
        self._sessions.pop(session_id, None)
        
        # Trigger event
        await self._trigger_event("closed", session)
        
        logger.info(f"Session closed: {session_id}, reason: {reason}")
        return session
    
    async def handle_interruption(self, session_id: str) -> Optional[Session]:
        """Handle user interruption"""
        session = await self.get_session(session_id)
        if not session:
            return None
        
        session.status = SessionStatus.INTERRUPTED
        session.stats["interruptions"] += 1
        session.update_activity()
        
        await self._cache_session(session)
        
        # Trigger event
        await self._trigger_event("interrupted", session)
        
        logger.info(f"Session interrupted: {session_id}")
        return session
    
    async def add_message(
        self,
        session_id: str,
        role: str,
        content: str
    ) -> Optional[Session]:
        """Add message to session context"""
        session = await self.get_session(session_id)
        if not session:
            return None
        
        session.context.add_message(role, content)
        session.stats["total_messages"] += 1
        if role == "user":
            session.stats["user_messages"] += 1
        else:
            session.stats["ai_messages"] += 1
        
        session.update_activity()
        await self._cache_session(session)
        
        return session
    
    async def get_context_messages(self, session_id: str) -> List[Dict[str, str]]:
        """Get conversation context for LLM"""
        session = await self.get_session(session_id)
        if not session:
            return []
        return session.context.get_messages_for_llm()
    
    async def clear_context(self, session_id: str) -> Optional[Session]:
        """Clear conversation context"""
        session = await self.get_session(session_id)
        if not session:
            return None
        
        session.context.clear()
        session.update_activity()
        await self._cache_session(session)
        
        return session
    
    async def update_stream_state(
        self,
        session_id: str,
        upstream_id: Optional[str] = None,
        downstream_id: Optional[str] = None,
        upstream_active: Optional[bool] = None,
        downstream_active: Optional[bool] = None
    ) -> Optional[Session]:
        """Update session stream state"""
        session = await self.get_session(session_id)
        if not session:
            return None
        
        if upstream_id is not None:
            session.stream_state.upstream_id = upstream_id
        if downstream_id is not None:
            session.stream_state.downstream_id = downstream_id
        if upstream_active is not None:
            session.stream_state.upstream_active = upstream_active
        if downstream_active is not None:
            session.stream_state.downstream_active = downstream_active
        
        session.update_activity()
        await self._cache_session(session)
        
        return session
    
    async def record_error(
        self,
        session_id: str,
        error: str
    ) -> Optional[Session]:
        """Record session error"""
        session = await self.get_session(session_id)
        if not session:
            return None
        
        session.last_error = error
        session.error_count += 1
        session.status = SessionStatus.ERROR
        
        await self._cache_session(session)
        await self._persist_session(session)
        
        await self._trigger_event("error", session)
        
        logger.error(f"Session error recorded: {session_id}, error: {error}")
        return session
    
    async def get_active_sessions(self) -> List[Session]:
        """Get all active sessions"""
        active_statuses = [
            SessionStatus.ACTIVE,
            SessionStatus.CONNECTING,
            SessionStatus.PAUSED
        ]
        return [s for s in self._sessions.values() if s.status in active_statuses]
    
    async def get_user_sessions(self, user_id: str) -> List[Session]:
        """Get all sessions for a user"""
        sessions_collection = self.mongo_db.sessions
        cursor = sessions_collection.find({"user_id": user_id})
        sessions = []
        async for doc in cursor:
            sessions.append(Session.from_dict(doc))
        return sessions
    
    def register_callback(self, event: str, callback: Callable):
        """Register event callback"""
        if event in self._event_callbacks:
            self._event_callbacks[event].append(callback)
    
    def unregister_callback(self, event: str, callback: Callable):
        """Unregister event callback"""
        if event in self._event_callbacks:
            self._event_callbacks[event].remove(callback)
    
    # Private methods
    
    async def _cache_session(self, session: Session):
        """Cache session in Redis"""
        if not self.redis_client:
            return
        
        key = f"{settings.redis.session_prefix}{session.id}"
        await self.redis_client.setex(
            key,
            settings.session.max_duration,
            session.model_dump_json()
        )
    
    async def _get_cached_session(self, session_id: str) -> Optional[Session]:
        """Get session from Redis cache"""
        if not self.redis_client:
            return None
        
        key = f"{settings.redis.session_prefix}{session_id}"
        data = await self.redis_client.get(key)
        if data:
            return Session.model_validate_json(data)
        return None
    
    async def _persist_session(self, session: Session):
        """Persist session to MongoDB"""
        if not self.mongo_db:
            return
        
        sessions_collection = self.mongo_db.sessions
        await sessions_collection.update_one(
            {"id": session.id},
            {"$set": session.model_dump()},
            upsert=True
        )
    
    async def _load_session(self, session_id: str) -> Optional[Session]:
        """Load session from MongoDB"""
        if not self.mongo_db:
            return None
        
        sessions_collection = self.mongo_db.sessions
        doc = await sessions_collection.find_one({"id": session_id})
        if doc:
            return Session.from_dict(doc)
        return None
    
    async def _get_active_session_count(self) -> int:
        """Get count of active sessions"""
        if not self.redis_client:
            return len(self._sessions)
        
        pattern = f"{settings.redis.session_prefix}*"
        keys = await self.redis_client.keys(pattern)
        return len(keys)
    
    async def _trigger_event(self, event: str, session: Session):
        """Trigger event callbacks"""
        if event in self._event_callbacks:
            for callback in self._event_callbacks[event]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(session)
                    else:
                        callback(session)
                except Exception as e:
                    logger.error(f"Event callback error: {e}")
    
    async def _cleanup_expired_sessions(self):
        """Background task to cleanup expired sessions"""
        while True:
            try:
                await asyncio.sleep(60)  # Check every minute
                
                now = datetime.utcnow()
                expired_sessions = []
                
                for session_id, session in list(self._sessions.items()):
                    # Check idle timeout
                    idle_time = (now - session.last_activity_at).total_seconds()
                    if idle_time > settings.session.idle_timeout:
                        expired_sessions.append(session_id)
                        continue
                    
                    # Check max duration
                    if session.started_at:
                        duration = (now - session.started_at).total_seconds()
                        if duration > settings.session.max_duration:
                            expired_sessions.append(session_id)
                
                for session_id in expired_sessions:
                    await self.close_session(session_id, reason="timeout")
                    logger.info(f"Session expired and closed: {session_id}")
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Session cleanup error: {e}")


# Singleton instance
session_manager = SessionManager()
