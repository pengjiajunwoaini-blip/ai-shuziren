"""
ASR (Automatic Speech Recognition) Service for AI Digital Human System
Provides streaming speech-to-text with VAD detection
"""

import asyncio
import time
import io
import numpy as np
from typing import Optional, Dict, Any, AsyncGenerator, Callable, List
from dataclasses import dataclass
from collections import deque
from loguru import logger

from config import settings
from models.message import ASRResult


@dataclass
class AudioChunk:
    """Audio chunk data"""
    data: bytes
    timestamp: float
    sample_rate: int
    channels: int
    format: str = "pcm"


@dataclass
class VADResult:
    """VAD detection result"""
    is_speech: bool
    confidence: float
    start_time: Optional[float] = None
    end_time: Optional[float] = None


class VADDetector:
    """
    Voice Activity Detection using WebRTC VAD
    """
    
    def __init__(self):
        self.vad = None
        self.threshold = settings.asr.vad_threshold
        self.min_silence_duration = settings.asr.vad_min_silence_duration
        self.sample_rate = settings.asr.sample_rate
        self._speech_buffer: deque = deque(maxlen=50)
        self._silence_duration = 0.0
        self._last_speech_time = 0.0
        self._initialized = False
        
    async def initialize(self):
        """Initialize VAD detector"""
        if self._initialized:
            return
            
        try:
            import webrtcvad
            self.vad = webrtcvad.Vad()
            self.vad.set_mode(2)  # Moderate aggressiveness
            self._initialized = True
            logger.info("VAD detector initialized")
        except Exception as e:
            logger.warning(f"VAD initialization failed, using fallback: {e}")
            self._initialized = True  # Use fallback
    
    def detect(self, audio_data: bytes, sample_rate: int = 16000) -> VADResult:
        """Detect voice activity in audio data"""
        if self.vad is None:
            return self._fallback_detect(audio_data)
        
        try:
            # WebRTC VAD requires specific frame sizes (10, 20, or 30 ms)
            frame_duration_ms = 30
            frame_size = int(sample_rate * frame_duration_ms / 1000) * 2  # 16-bit audio
            
            is_speech = False
            speech_frames = 0
            total_frames = 0
            
            for i in range(0, len(audio_data) - frame_size, frame_size):
                frame = audio_data[i:i + frame_size]
                if len(frame) == frame_size:
                    try:
                        if self.vad.is_speech(frame, sample_rate):
                            speech_frames += 1
                        total_frames += 1
                    except Exception:
                        pass
            
            if total_frames > 0:
                confidence = speech_frames / total_frames
                is_speech = confidence > self.threshold
                
                self._speech_buffer.append(is_speech)
                
                if is_speech:
                    self._last_speech_time = time.time()
                    self._silence_duration = 0.0
                else:
                    self._silence_duration = time.time() - self._last_speech_time
                
                return VADResult(
                    is_speech=is_speech,
                    confidence=confidence
                )
            
        except Exception as e:
            logger.error(f"VAD detection error: {e}")
        
        return self._fallback_detect(audio_data)
    
    def _fallback_detect(self, audio_data: bytes) -> VADResult:
        """Fallback VAD using energy-based detection"""
        try:
            audio_array = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32)
            energy = np.sqrt(np.mean(audio_array ** 2))
            normalized_energy = min(energy / 3000.0, 1.0)  # Normalize
            is_speech = normalized_energy > self.threshold
            
            return VADResult(
                is_speech=is_speech,
                confidence=normalized_energy
            )
        except Exception as e:
            logger.error(f"Fallback VAD error: {e}")
            return VADResult(is_speech=False, confidence=0.0)
    
    def is_end_of_speech(self) -> bool:
        """Check if speech has ended (silence detected)"""
        return self._silence_duration > self.min_silence_duration
    
    def reset(self):
        """Reset VAD state"""
        self._speech_buffer.clear()
        self._silence_duration = 0.0
        self._last_speech_time = 0.0


class ASRService:
    """
    ASR Service with streaming support
    Uses Faster Whisper for efficient speech recognition
    """
    
    def __init__(self):
        self.model = None
        self.vad = VADDetector()
        self._initialized = False
        self._audio_buffer: Dict[str, deque] = {}
        self._processing_lock = asyncio.Lock()
        
    async def initialize(self):
        """Initialize ASR model"""
        if self._initialized:
            return
            
        try:
            await self.vad.initialize()
            
            # Initialize Faster Whisper
            from faster_whisper import WhisperModel
            
            logger.info(f"Loading ASR model: {settings.asr.model_name}")
            
            self.model = WhisperModel(
                settings.asr.model_name,
                device=settings.asr.device,
                compute_type=settings.asr.compute_type,
                download_root=settings.asr.model_path
            )
            
            self._initialized = True
            logger.info("ASR service initialized successfully")
            
        except Exception as e:
            logger.error(f"ASR initialization failed: {e}")
            # Use fallback mode
            self._initialized = True
            logger.warning("ASR running in fallback mode")
    
    async def shutdown(self):
        """Shutdown ASR service"""
        logger.info("Shutting down ASR service")
        self.model = None
        self._initialized = False
    
    def create_session_buffer(self, session_id: str):
        """Create audio buffer for session"""
        self._audio_buffer[session_id] = deque(maxlen=1000)
    
    def remove_session_buffer(self, session_id: str):
        """Remove session audio buffer"""
        self._audio_buffer.pop(session_id, None)
    
    async def process_audio_chunk(
        self,
        session_id: str,
        audio_chunk: AudioChunk
    ) -> Optional[VADResult]:
        """Process incoming audio chunk with VAD"""
        # VAD detection
        vad_result = self.vad.detect(
            audio_chunk.data,
            audio_chunk.sample_rate
        )
        
        # Buffer speech audio
        if session_id in self._audio_buffer and vad_result.is_speech:
            self._audio_buffer[session_id].append(audio_chunk)
        
        return vad_result
    
    async def transcribe_buffer(
        self,
        session_id: str,
        clear_buffer: bool = True
    ) -> Optional[ASRResult]:
        """Transcribe buffered audio"""
        if session_id not in self._audio_buffer:
            return None
        
        buffer = self._audio_buffer[session_id]
        if not buffer:
            return None
        
        # Combine audio chunks
        audio_data = b"".join(chunk.data for chunk in buffer)
        
        if clear_buffer:
            buffer.clear()
        
        return await self.transcribe_audio(audio_data)
    
    async def transcribe_audio(
        self,
        audio_data: bytes,
        language: Optional[str] = None
    ) -> Optional[ASRResult]:
        """Transcribe audio data"""
        if not self.model:
            return self._fallback_transcribe(audio_data)
        
        start_time = time.time()
        
        try:
            async with self._processing_lock:
                # Convert bytes to numpy array
                audio_array = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0
                
                # Run transcription
                segments, info = self.model.transcribe(
                    audio_array,
                    language=language or settings.asr.language,
                    beam_size=5,
                    vad_filter=True,
                    vad_parameters={
                        "threshold": settings.asr.vad_threshold,
                        "min_silence_duration_ms": int(settings.asr.vad_min_silence_duration * 1000)
                    }
                )
                
                # Collect results
                text_parts = []
                segment_list = []
                
                for segment in segments:
                    text_parts.append(segment.text)
                    segment_list.append({
                        "start": segment.start,
                        "end": segment.end,
                        "text": segment.text,
                        "confidence": segment.avg_logprob
                    })
                
                full_text = "".join(text_parts).strip()
                
                processing_time = time.time() - start_time
                
                return ASRResult(
                    text=full_text,
                    language=info.language,
                    confidence=info.language_probability,
                    segments=segment_list,
                    processing_time=processing_time,
                    is_final=True
                )
                
        except Exception as e:
            logger.error(f"Transcription error: {e}")
            return None
    
    async def transcribe_stream(
        self,
        audio_stream: AsyncGenerator[AudioChunk, None],
        session_id: str,
        on_partial: Optional[Callable[[str], None]] = None,
        on_final: Optional[Callable[[ASRResult], None]] = None
    ) -> AsyncGenerator[ASRResult, None]:
        """
        Streaming transcription with real-time partial results
        """
        self.create_session_buffer(session_id)
        accumulated_audio = []
        last_transcription_time = time.time()
        transcription_interval = 0.5  # Transcribe every 0.5 seconds
        
        try:
            async for chunk in audio_stream:
                # VAD detection
                vad_result = await self.process_audio_chunk(session_id, chunk)
                
                if vad_result.is_speech:
                    accumulated_audio.append(chunk.data)
                    
                    # Check if we should transcribe
                    current_time = time.time()
                    if current_time - last_transcription_time >= transcription_interval:
                        # Transcribe accumulated audio
                        audio_data = b"".join(accumulated_audio)
                        result = await self.transcribe_audio(audio_data)
                        
                        if result and result.text:
                            if on_partial:
                                on_partial(result.text)
                            
                            # Yield partial result
                            result.is_final = False
                            yield result
                        
                        last_transcription_time = current_time
                
                elif self.vad.is_end_of_speech() and accumulated_audio:
                    # End of speech detected, transcribe final
                    audio_data = b"".join(accumulated_audio)
                    result = await self.transcribe_audio(audio_data)
                    
                    if result and result.text:
                        result.is_final = True
                        if on_final:
                            on_final(result)
                        yield result
                    
                    accumulated_audio.clear()
                    self.vad.reset()
            
            # Process any remaining audio
            if accumulated_audio:
                audio_data = b"".join(accumulated_audio)
                result = await self.transcribe_audio(audio_data)
                if result and result.text:
                    result.is_final = True
                    if on_final:
                        on_final(result)
                    yield result
                    
        finally:
            self.remove_session_buffer(session_id)
    
    def _fallback_transcribe(self, audio_data: bytes) -> Optional[ASRResult]:
        """Fallback transcription (placeholder)"""
        logger.warning("Using fallback transcription")
        return ASRResult(
            text="",
            language=settings.asr.language,
            confidence=0.0,
            segments=[],
            processing_time=0.0,
            is_final=True
        )
    
    def check_voice_activity(self, audio_data: bytes) -> VADResult:
        """Check voice activity in audio data"""
        return self.vad.detect(audio_data)
    
    def reset_vad(self):
        """Reset VAD state"""
        self.vad.reset()


# Singleton instance
asr_service = ASRService()
