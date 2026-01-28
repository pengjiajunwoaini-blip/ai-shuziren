"""
Interaction Pipeline for AI Digital Human System
Orchestrates the complete flow: Audio -> ASR -> LLM -> TTS -> LipSync
"""

import asyncio
import time
from typing import Optional, Dict, Any, AsyncGenerator, Callable, List
from dataclasses import dataclass, field
from enum import Enum
from loguru import logger

from config import settings
from models.session import Session, SessionStatus
from models.message import ASRResult, LLMResult, TTSResult, LipSyncResult, LipSyncFrame
from services.session_manager import session_manager
from services.asr_service import asr_service, AudioChunk
from services.llm_service import llm_service, TextBuffer
from services.tts_service import tts_service
from services.lipsync_service import lipsync_service


class PipelineState(str, Enum):
    """Pipeline state enumeration"""
    IDLE = "idle"
    LISTENING = "listening"
    PROCESSING_ASR = "processing_asr"
    PROCESSING_LLM = "processing_llm"
    GENERATING_AUDIO = "generating_audio"
    PLAYING = "playing"
    INTERRUPTED = "interrupted"
    ERROR = "error"


@dataclass
class PipelineContext:
    """Context for a single interaction"""
    session_id: str
    state: PipelineState = PipelineState.IDLE
    
    # Timestamps
    start_time: float = field(default_factory=time.time)
    asr_start_time: Optional[float] = None
    llm_start_time: Optional[float] = None
    tts_start_time: Optional[float] = None
    
    # Results
    asr_result: Optional[ASRResult] = None
    llm_text: str = ""
    tts_chunks: List[bytes] = field(default_factory=list)
    lipsync_frames: List[LipSyncFrame] = field(default_factory=list)
    
    # Control flags
    interrupted: bool = False
    cancelled: bool = False
    
    def reset(self):
        """Reset context for new interaction"""
        self.state = PipelineState.IDLE
        self.start_time = time.time()
        self.asr_start_time = None
        self.llm_start_time = None
        self.tts_start_time = None
        self.asr_result = None
        self.llm_text = ""
        self.tts_chunks = []
        self.lipsync_frames = []
        self.interrupted = False


@dataclass
class PipelineOutput:
    """Output from pipeline"""
    type: str  # text, audio, lipsync, status
    data: Any
    timestamp: float = field(default_factory=time.time)


class InteractionPipeline:
    """
    Main interaction pipeline
    Handles the complete flow from voice input to digital human output
    """
    
    def __init__(self):
        self._contexts: Dict[str, PipelineContext] = {}
        self._initialized = False
        
        # Callbacks
        self._on_asr_partial: Optional[Callable] = None
        self._on_asr_final: Optional[Callable] = None
        self._on_llm_token: Optional[Callable] = None
        self._on_tts_chunk: Optional[Callable] = None
        self._on_lipsync_frame: Optional[Callable] = None
        self._on_state_change: Optional[Callable] = None
        
    async def initialize(self):
        """Initialize pipeline and all services"""
        if self._initialized:
            return
            
        try:
            # Initialize all services
            await asyncio.gather(
                session_manager.initialize(),
                asr_service.initialize(),
                llm_service.initialize(),
                tts_service.initialize(),
                lipsync_service.initialize()
            )
            
            self._initialized = True
            logger.info("Interaction pipeline initialized")
            
        except Exception as e:
            logger.error(f"Pipeline initialization failed: {e}")
            raise
    
    async def shutdown(self):
        """Shutdown pipeline and all services"""
        logger.info("Shutting down interaction pipeline")
        
        # Cancel all active contexts
        for ctx in self._contexts.values():
            ctx.cancelled = True
        
        # Shutdown all services
        await asyncio.gather(
            session_manager.shutdown(),
            asr_service.shutdown(),
            llm_service.shutdown(),
            tts_service.shutdown(),
            lipsync_service.shutdown(),
            return_exceptions=True
        )
        
        self._initialized = False
    
    def create_context(self, session_id: str) -> PipelineContext:
        """Create pipeline context for session"""
        ctx = PipelineContext(session_id=session_id)
        self._contexts[session_id] = ctx
        return ctx
    
    def get_context(self, session_id: str) -> Optional[PipelineContext]:
        """Get pipeline context"""
        return self._contexts.get(session_id)
    
    def remove_context(self, session_id: str):
        """Remove pipeline context"""
        self._contexts.pop(session_id, None)
    
    async def process_audio_stream(
        self,
        session_id: str,
        audio_stream: AsyncGenerator[AudioChunk, None]
    ) -> AsyncGenerator[PipelineOutput, None]:
        """
        Process audio stream through the complete pipeline
        Yields outputs as they become available
        """
        ctx = self.get_context(session_id)
        if not ctx:
            ctx = self.create_context(session_id)
        
        ctx.reset()
        ctx.state = PipelineState.LISTENING
        yield PipelineOutput(type="status", data={"state": ctx.state.value})
        
        try:
            # Phase 1: ASR - Stream audio and get transcription
            asr_text = ""
            ctx.asr_start_time = time.time()
            ctx.state = PipelineState.PROCESSING_ASR
            yield PipelineOutput(type="status", data={"state": ctx.state.value})
            
            async for asr_result in asr_service.transcribe_stream(
                audio_stream,
                session_id
            ):
                if ctx.interrupted or ctx.cancelled:
                    break
                
                if not asr_result.is_final:
                    yield PipelineOutput(type="asr_partial", data=asr_result.text)
                else:
                    asr_text = asr_result.text
                    ctx.asr_result = asr_result
                    yield PipelineOutput(type="asr_final", data=asr_result.text)
            
            if not asr_text or ctx.interrupted or ctx.cancelled:
                ctx.state = PipelineState.IDLE
                yield PipelineOutput(type="status", data={"state": ctx.state.value})
                return
            
            # Add user message to context
            await session_manager.add_message(session_id, "user", asr_text)
            
            # Phase 2: LLM - Generate response
            ctx.llm_start_time = time.time()
            ctx.state = PipelineState.PROCESSING_LLM
            yield PipelineOutput(type="status", data={"state": ctx.state.value})
            
            # Get conversation context
            messages = await session_manager.get_context_messages(session_id)
            
            # Text buffer for TTS optimization
            text_buffer = TextBuffer(min_length=15, max_length=80)
            full_response = ""
            
            # Start TTS and LipSync tasks
            tts_queue: asyncio.Queue = asyncio.Queue()
            lipsync_queue: asyncio.Queue = asyncio.Queue()
            output_queue: asyncio.Queue = asyncio.Queue()
            
            # TTS worker task
            async def tts_worker():
                ctx.tts_start_time = time.time()
                while True:
                    text_chunk = await tts_queue.get()
                    if text_chunk is None:
                        await lipsync_queue.put(None)
                        break
                    
                    if ctx.interrupted or ctx.cancelled:
                        continue
                    
                    async for audio_chunk in tts_service.synthesize_stream(text_chunk):
                        if ctx.interrupted or ctx.cancelled:
                            break
                        ctx.tts_chunks.append(audio_chunk)
                        await lipsync_queue.put(audio_chunk)
                        await output_queue.put(
                            PipelineOutput(type="audio", data=audio_chunk)
                        )
            
            # LipSync worker task
            async def lipsync_worker():
                while True:
                    audio_chunk = await lipsync_queue.get()
                    if audio_chunk is None:
                        break
                    
                    if ctx.interrupted or ctx.cancelled:
                        continue
                    
                    # Generate lip sync frames
                    frames = await self._generate_lipsync_for_chunk(audio_chunk)
                    ctx.lipsync_frames.extend(frames)
                    
                    for frame in frames:
                        await output_queue.put(
                            PipelineOutput(type="lipsync", data=frame)
                        )
            
            # Start worker tasks
            tts_task = asyncio.create_task(tts_worker())
            lipsync_task = asyncio.create_task(lipsync_worker())
            
            # Output collector task
            async def output_collector():
                while True:
                    try:
                        output = await asyncio.wait_for(output_queue.get(), timeout=0.1)
                        yield output
                    except asyncio.TimeoutError:
                        if tts_task.done() and lipsync_task.done() and output_queue.empty():
                            break
                        continue
            
            # Stream LLM response
            ctx.state = PipelineState.GENERATING_AUDIO
            
            async for token in llm_service.generate_stream(messages):
                if ctx.interrupted or ctx.cancelled:
                    break
                
                full_response += token
                ctx.llm_text = full_response
                
                yield PipelineOutput(type="llm_token", data=token)
                
                # Buffer text for TTS
                chunks = text_buffer.add(token)
                for chunk in chunks:
                    await tts_queue.put(chunk)
            
            # Flush remaining text
            remaining = text_buffer.flush()
            if remaining:
                await tts_queue.put(remaining)
            
            # Signal end of text
            await tts_queue.put(None)
            
            # Add assistant message to context
            if full_response:
                await session_manager.add_message(session_id, "assistant", full_response)
            
            # Wait for TTS and LipSync to complete
            ctx.state = PipelineState.PLAYING
            yield PipelineOutput(type="status", data={"state": ctx.state.value})
            
            # Yield remaining outputs
            async for output in output_collector():
                yield output
            
            await tts_task
            await lipsync_task
            
            # Complete
            ctx.state = PipelineState.IDLE
            yield PipelineOutput(type="status", data={
                "state": ctx.state.value,
                "metrics": self._get_metrics(ctx)
            })
            
        except asyncio.CancelledError:
            ctx.cancelled = True
            ctx.state = PipelineState.IDLE
            raise
            
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            ctx.state = PipelineState.ERROR
            await session_manager.record_error(session_id, str(e))
            yield PipelineOutput(type="error", data=str(e))
    
    async def process_text_input(
        self,
        session_id: str,
        text: str
    ) -> AsyncGenerator[PipelineOutput, None]:
        """
        Process text input (skip ASR)
        """
        ctx = self.get_context(session_id)
        if not ctx:
            ctx = self.create_context(session_id)
        
        ctx.reset()
        
        try:
            # Add user message
            await session_manager.add_message(session_id, "user", text)
            
            # Get conversation context
            messages = await session_manager.get_context_messages(session_id)
            
            # LLM processing
            ctx.state = PipelineState.PROCESSING_LLM
            ctx.llm_start_time = time.time()
            yield PipelineOutput(type="status", data={"state": ctx.state.value})
            
            text_buffer = TextBuffer(min_length=15, max_length=80)
            full_response = ""
            
            async for token in llm_service.generate_stream(messages):
                if ctx.interrupted or ctx.cancelled:
                    break
                
                full_response += token
                yield PipelineOutput(type="llm_token", data=token)
                
                # Generate TTS for complete sentences
                chunks = text_buffer.add(token)
                for chunk in chunks:
                    ctx.state = PipelineState.GENERATING_AUDIO
                    async for audio in tts_service.synthesize_stream(chunk):
                        if ctx.interrupted:
                            break
                        yield PipelineOutput(type="audio", data=audio)
                        
                        # Generate lip sync
                        frames = await self._generate_lipsync_for_chunk(audio)
                        for frame in frames:
                            yield PipelineOutput(type="lipsync", data=frame)
            
            # Flush remaining
            remaining = text_buffer.flush()
            if remaining:
                async for audio in tts_service.synthesize_stream(remaining):
                    if ctx.interrupted:
                        break
                    yield PipelineOutput(type="audio", data=audio)
                    
                    frames = await self._generate_lipsync_for_chunk(audio)
                    for frame in frames:
                        yield PipelineOutput(type="lipsync", data=frame)
            
            # Add assistant message
            if full_response:
                await session_manager.add_message(session_id, "assistant", full_response)
            
            ctx.state = PipelineState.IDLE
            yield PipelineOutput(type="status", data={
                "state": ctx.state.value,
                "metrics": self._get_metrics(ctx)
            })
            
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            ctx.state = PipelineState.ERROR
            yield PipelineOutput(type="error", data=str(e))
    
    async def interrupt(self, session_id: str):
        """Interrupt current interaction"""
        ctx = self.get_context(session_id)
        if ctx:
            ctx.interrupted = True
            ctx.state = PipelineState.INTERRUPTED
            await session_manager.handle_interruption(session_id)
            logger.info(f"Pipeline interrupted for session: {session_id}")
    
    async def cancel(self, session_id: str):
        """Cancel and cleanup session"""
        ctx = self.get_context(session_id)
        if ctx:
            ctx.cancelled = True
            ctx.state = PipelineState.IDLE
        self.remove_context(session_id)
        logger.info(f"Pipeline cancelled for session: {session_id}")
    
    async def _generate_lipsync_for_chunk(
        self,
        audio_chunk: bytes
    ) -> List[LipSyncFrame]:
        """Generate lip sync frames for audio chunk"""
        result = await lipsync_service.generate_lipsync(
            audio_chunk,
            sample_rate=settings.tts.sample_rate
        )
        return result.frames
    
    def _get_metrics(self, ctx: PipelineContext) -> Dict[str, Any]:
        """Get pipeline metrics"""
        now = time.time()
        metrics = {
            "total_time": now - ctx.start_time
        }
        
        if ctx.asr_start_time:
            if ctx.llm_start_time:
                metrics["asr_time"] = ctx.llm_start_time - ctx.asr_start_time
            else:
                metrics["asr_time"] = now - ctx.asr_start_time
        
        if ctx.llm_start_time:
            if ctx.tts_start_time:
                metrics["llm_time"] = ctx.tts_start_time - ctx.llm_start_time
            else:
                metrics["llm_time"] = now - ctx.llm_start_time
        
        if ctx.tts_start_time:
            metrics["tts_time"] = now - ctx.tts_start_time
        
        metrics["text_length"] = len(ctx.llm_text)
        metrics["audio_chunks"] = len(ctx.tts_chunks)
        metrics["lipsync_frames"] = len(ctx.lipsync_frames)
        
        return metrics
    
    def set_callbacks(
        self,
        on_asr_partial: Optional[Callable] = None,
        on_asr_final: Optional[Callable] = None,
        on_llm_token: Optional[Callable] = None,
        on_tts_chunk: Optional[Callable] = None,
        on_lipsync_frame: Optional[Callable] = None,
        on_state_change: Optional[Callable] = None
    ):
        """Set pipeline callbacks"""
        self._on_asr_partial = on_asr_partial
        self._on_asr_final = on_asr_final
        self._on_llm_token = on_llm_token
        self._on_tts_chunk = on_tts_chunk
        self._on_lipsync_frame = on_lipsync_frame
        self._on_state_change = on_state_change


# Singleton instance
pipeline = InteractionPipeline()
