"""
TTS (Text-to-Speech) Service for AI Digital Human System
Provides streaming text-to-speech synthesis
"""

import asyncio
import time
import io
from typing import Optional, Dict, Any, AsyncGenerator, Callable
from loguru import logger

from config import settings
from models.message import TTSResult


class TTSService:
    """
    TTS Service with streaming support
    Supports multiple TTS providers (Edge TTS, Azure, Custom)
    """
    
    def __init__(self):
        self.provider = settings.tts.provider
        self.voice = settings.tts.voice
        self._initialized = False
        
    async def initialize(self):
        """Initialize TTS service"""
        if self._initialized:
            return
            
        try:
            if self.provider == "edge":
                await self._init_edge()
            elif self.provider == "azure":
                await self._init_azure()
            else:
                await self._init_custom()
            
            self._initialized = True
            logger.info(f"TTS service initialized: {self.provider}/{self.voice}")
            
        except Exception as e:
            logger.error(f"TTS initialization failed: {e}")
            self._initialized = True  # Allow fallback mode
    
    async def _init_edge(self):
        """Initialize Edge TTS"""
        import edge_tts
        # Test voice availability
        voices = await edge_tts.list_voices()
        voice_names = [v["Name"] for v in voices]
        if self.voice not in voice_names:
            logger.warning(f"Voice {self.voice} not found, using default")
        logger.info("Edge TTS initialized")
    
    async def _init_azure(self):
        """Initialize Azure TTS"""
        import azure.cognitiveservices.speech as speechsdk
        
        speech_config = speechsdk.SpeechConfig(
            subscription=settings.tts.api_key,
            region=settings.tts.api_base or "eastus"
        )
        speech_config.speech_synthesis_voice_name = self.voice
        
        self.speech_config = speech_config
        logger.info("Azure TTS initialized")
    
    async def _init_custom(self):
        """Initialize custom TTS"""
        import aiohttp
        self.http_client = aiohttp.ClientSession()
        logger.info("Custom TTS initialized")
    
    async def shutdown(self):
        """Shutdown TTS service"""
        logger.info("Shutting down TTS service")
        if hasattr(self, 'http_client'):
            await self.http_client.close()
        self._initialized = False
    
    async def synthesize(
        self,
        text: str,
        voice: Optional[str] = None,
        **kwargs
    ) -> TTSResult:
        """Synthesize speech from text"""
        start_time = time.time()
        voice = voice or self.voice
        
        try:
            if self.provider == "edge":
                audio_data = await self._synthesize_edge(text, voice, **kwargs)
            elif self.provider == "azure":
                audio_data = await self._synthesize_azure(text, voice, **kwargs)
            else:
                audio_data = await self._synthesize_custom(text, voice, **kwargs)
            
            duration = self._estimate_duration(audio_data)
            
            return TTSResult(
                audio_data=audio_data,
                duration=duration,
                format="mp3",
                sample_rate=settings.tts.sample_rate,
                processing_time=time.time() - start_time
            )
            
        except Exception as e:
            logger.error(f"TTS synthesis error: {e}")
            return TTSResult(
                audio_data=None,
                duration=0,
                processing_time=time.time() - start_time
            )
    
    async def synthesize_stream(
        self,
        text: str,
        voice: Optional[str] = None,
        on_chunk: Optional[Callable[[bytes], None]] = None,
        **kwargs
    ) -> AsyncGenerator[bytes, None]:
        """Stream synthesized speech"""
        voice = voice or self.voice
        
        try:
            if self.provider == "edge":
                async for chunk in self._stream_edge(text, voice, **kwargs):
                    if on_chunk:
                        on_chunk(chunk)
                    yield chunk
            elif self.provider == "azure":
                async for chunk in self._stream_azure(text, voice, **kwargs):
                    if on_chunk:
                        on_chunk(chunk)
                    yield chunk
            else:
                async for chunk in self._stream_custom(text, voice, **kwargs):
                    if on_chunk:
                        on_chunk(chunk)
                    yield chunk
                    
        except Exception as e:
            logger.error(f"TTS streaming error: {e}")
    
    async def _synthesize_edge(
        self,
        text: str,
        voice: str,
        **kwargs
    ) -> bytes:
        """Synthesize using Edge TTS"""
        import edge_tts
        
        communicate = edge_tts.Communicate(
            text,
            voice,
            rate=kwargs.get("rate", settings.tts.rate),
            pitch=kwargs.get("pitch", settings.tts.pitch),
            volume=kwargs.get("volume", settings.tts.volume)
        )
        
        audio_chunks = []
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_chunks.append(chunk["data"])
        
        return b"".join(audio_chunks)
    
    async def _stream_edge(
        self,
        text: str,
        voice: str,
        **kwargs
    ) -> AsyncGenerator[bytes, None]:
        """Stream using Edge TTS"""
        import edge_tts
        
        communicate = edge_tts.Communicate(
            text,
            voice,
            rate=kwargs.get("rate", settings.tts.rate),
            pitch=kwargs.get("pitch", settings.tts.pitch),
            volume=kwargs.get("volume", settings.tts.volume)
        )
        
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                yield chunk["data"]
    
    async def _synthesize_azure(
        self,
        text: str,
        voice: str,
        **kwargs
    ) -> bytes:
        """Synthesize using Azure TTS"""
        import azure.cognitiveservices.speech as speechsdk
        
        self.speech_config.speech_synthesis_voice_name = voice
        
        synthesizer = speechsdk.SpeechSynthesizer(
            speech_config=self.speech_config,
            audio_config=None
        )
        
        # Build SSML
        ssml = self._build_ssml(text, voice, **kwargs)
        
        result = synthesizer.speak_ssml_async(ssml).get()
        
        if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
            return result.audio_data
        else:
            raise Exception(f"Azure TTS error: {result.reason}")
    
    async def _stream_azure(
        self,
        text: str,
        voice: str,
        **kwargs
    ) -> AsyncGenerator[bytes, None]:
        """Stream using Azure TTS"""
        import azure.cognitiveservices.speech as speechsdk
        
        self.speech_config.speech_synthesis_voice_name = voice
        
        # Use pull stream for async streaming
        pull_stream = speechsdk.audio.PullAudioOutputStream()
        audio_config = speechsdk.audio.AudioOutputConfig(stream=pull_stream)
        
        synthesizer = speechsdk.SpeechSynthesizer(
            speech_config=self.speech_config,
            audio_config=audio_config
        )
        
        ssml = self._build_ssml(text, voice, **kwargs)
        
        # Start synthesis
        result_future = synthesizer.speak_ssml_async(ssml)
        
        # Read chunks
        chunk_size = settings.tts.chunk_size
        while True:
            chunk = bytes(chunk_size)
            read_size = pull_stream.read(chunk)
            if read_size == 0:
                break
            yield chunk[:read_size]
        
        # Wait for completion
        result_future.get()
    
    async def _synthesize_custom(
        self,
        text: str,
        voice: str,
        **kwargs
    ) -> bytes:
        """Synthesize using custom endpoint"""
        async with self.http_client.post(
            settings.tts.api_base,
            json={
                "text": text,
                "voice": voice,
                "rate": kwargs.get("rate", settings.tts.rate),
                "pitch": kwargs.get("pitch", settings.tts.pitch)
            },
            headers={"Authorization": f"Bearer {settings.tts.api_key}"}
        ) as response:
            return await response.read()
    
    async def _stream_custom(
        self,
        text: str,
        voice: str,
        **kwargs
    ) -> AsyncGenerator[bytes, None]:
        """Stream using custom endpoint"""
        async with self.http_client.post(
            settings.tts.api_base,
            json={
                "text": text,
                "voice": voice,
                "rate": kwargs.get("rate", settings.tts.rate),
                "pitch": kwargs.get("pitch", settings.tts.pitch),
                "stream": True
            },
            headers={"Authorization": f"Bearer {settings.tts.api_key}"}
        ) as response:
            async for chunk in response.content.iter_chunked(settings.tts.chunk_size):
                yield chunk
    
    def _build_ssml(self, text: str, voice: str, **kwargs) -> str:
        """Build SSML for Azure TTS"""
        rate = kwargs.get("rate", settings.tts.rate)
        pitch = kwargs.get("pitch", settings.tts.pitch)
        
        return f"""
        <speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="zh-CN">
            <voice name="{voice}">
                <prosody rate="{rate}" pitch="{pitch}">
                    {text}
                </prosody>
            </voice>
        </speak>
        """
    
    def _estimate_duration(self, audio_data: bytes) -> float:
        """Estimate audio duration from data"""
        if not audio_data:
            return 0.0
        
        # Rough estimation based on bitrate
        # For MP3 at 32kbps: duration = bytes / (32000 / 8)
        return len(audio_data) / 4000
    
    async def list_voices(self) -> list:
        """List available voices"""
        if self.provider == "edge":
            import edge_tts
            voices = await edge_tts.list_voices()
            return [
                {
                    "name": v["Name"],
                    "locale": v["Locale"],
                    "gender": v["Gender"],
                    "type": "edge"
                }
                for v in voices
            ]
        
        return []


# Singleton instance
tts_service = TTSService()
