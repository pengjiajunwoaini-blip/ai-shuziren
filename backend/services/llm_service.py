"""
LLM (Large Language Model) Service for AI Digital Human System
Provides streaming LLM integration with context management
"""

import asyncio
import time
from typing import Optional, Dict, Any, AsyncGenerator, List, Callable
from loguru import logger
import tiktoken

from config import settings
from models.message import LLMResult


class LLMService:
    """
    LLM Service with streaming support
    Supports multiple LLM providers (OpenAI, Anthropic, Custom)
    """
    
    def __init__(self):
        self.client = None
        self.provider = settings.llm.provider
        self.model_name = settings.llm.model_name
        self._initialized = False
        self._tokenizer = None
        
    async def initialize(self):
        """Initialize LLM client"""
        if self._initialized:
            return
            
        try:
            if self.provider == "openai":
                await self._init_openai()
            elif self.provider == "anthropic":
                await self._init_anthropic()
            else:
                await self._init_custom()
            
            # Initialize tokenizer
            try:
                self._tokenizer = tiktoken.encoding_for_model(self.model_name)
            except Exception:
                self._tokenizer = tiktoken.get_encoding("cl100k_base")
            
            self._initialized = True
            logger.info(f"LLM service initialized: {self.provider}/{self.model_name}")
            
        except Exception as e:
            logger.error(f"LLM initialization failed: {e}")
            self._initialized = True  # Allow fallback mode
    
    async def _init_openai(self):
        """Initialize OpenAI client"""
        from openai import AsyncOpenAI
        
        self.client = AsyncOpenAI(
            api_key=settings.llm.api_key,
            base_url=settings.llm.api_base,
            timeout=settings.llm.timeout
        )
        logger.info("OpenAI client initialized")
    
    async def _init_anthropic(self):
        """Initialize Anthropic client"""
        from anthropic import AsyncAnthropic
        
        self.client = AsyncAnthropic(
            api_key=settings.llm.api_key,
            timeout=settings.llm.timeout
        )
        logger.info("Anthropic client initialized")
    
    async def _init_custom(self):
        """Initialize custom LLM client"""
        import aiohttp
        
        self.client = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=settings.llm.timeout)
        )
        logger.info("Custom LLM client initialized")
    
    async def shutdown(self):
        """Shutdown LLM service"""
        logger.info("Shutting down LLM service")
        if hasattr(self.client, 'close'):
            await self.client.close()
        self._initialized = False
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in text"""
        if self._tokenizer:
            return len(self._tokenizer.encode(text))
        return len(text) // 4  # Rough estimate
    
    def truncate_context(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = None
    ) -> List[Dict[str, str]]:
        """Truncate context to fit within token limit"""
        max_tokens = max_tokens or settings.llm.context_window
        
        total_tokens = 0
        truncated_messages = []
        
        # Always include system message
        for msg in messages:
            if msg.get("role") == "system":
                truncated_messages.append(msg)
                total_tokens += self.count_tokens(msg.get("content", ""))
                break
        
        # Add messages from the end (most recent first)
        for msg in reversed(messages):
            if msg.get("role") == "system":
                continue
            
            msg_tokens = self.count_tokens(msg.get("content", ""))
            if total_tokens + msg_tokens < max_tokens:
                truncated_messages.insert(1, msg)  # Insert after system message
                total_tokens += msg_tokens
            else:
                break
        
        return truncated_messages
    
    async def generate(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> LLMResult:
        """Generate response (non-streaming)"""
        start_time = time.time()
        
        # Truncate context if needed
        messages = self.truncate_context(messages)
        
        try:
            if self.provider == "openai":
                result = await self._generate_openai(messages, **kwargs)
            elif self.provider == "anthropic":
                result = await self._generate_anthropic(messages, **kwargs)
            else:
                result = await self._generate_custom(messages, **kwargs)
            
            result.processing_time = time.time() - start_time
            return result
            
        except Exception as e:
            logger.error(f"LLM generation error: {e}")
            return LLMResult(
                text="抱歉，我遇到了一些问题，请稍后再试。",
                model=self.model_name,
                processing_time=time.time() - start_time
            )
    
    async def generate_stream(
        self,
        messages: List[Dict[str, str]],
        on_token: Optional[Callable[[str], None]] = None,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Generate streaming response"""
        # Truncate context if needed
        messages = self.truncate_context(messages)
        
        try:
            if self.provider == "openai":
                async for token in self._stream_openai(messages, **kwargs):
                    if on_token:
                        on_token(token)
                    yield token
            elif self.provider == "anthropic":
                async for token in self._stream_anthropic(messages, **kwargs):
                    if on_token:
                        on_token(token)
                    yield token
            else:
                async for token in self._stream_custom(messages, **kwargs):
                    if on_token:
                        on_token(token)
                    yield token
                    
        except Exception as e:
            logger.error(f"LLM streaming error: {e}")
            yield "抱歉，我遇到了一些问题，请稍后再试。"
    
    async def _generate_openai(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> LLMResult:
        """Generate using OpenAI"""
        response = await self.client.chat.completions.create(
            model=kwargs.get("model", self.model_name),
            messages=messages,
            max_tokens=kwargs.get("max_tokens", settings.llm.max_tokens),
            temperature=kwargs.get("temperature", settings.llm.temperature),
            top_p=kwargs.get("top_p", settings.llm.top_p),
            stream=False
        )
        
        return LLMResult(
            text=response.choices[0].message.content,
            model=response.model,
            prompt_tokens=response.usage.prompt_tokens,
            completion_tokens=response.usage.completion_tokens,
            total_tokens=response.usage.total_tokens,
            finish_reason=response.choices[0].finish_reason
        )
    
    async def _stream_openai(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream using OpenAI"""
        stream = await self.client.chat.completions.create(
            model=kwargs.get("model", self.model_name),
            messages=messages,
            max_tokens=kwargs.get("max_tokens", settings.llm.max_tokens),
            temperature=kwargs.get("temperature", settings.llm.temperature),
            top_p=kwargs.get("top_p", settings.llm.top_p),
            stream=True
        )
        
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
    
    async def _generate_anthropic(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> LLMResult:
        """Generate using Anthropic"""
        # Extract system message
        system_msg = ""
        chat_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_msg = msg["content"]
            else:
                chat_messages.append(msg)
        
        response = await self.client.messages.create(
            model=kwargs.get("model", self.model_name),
            max_tokens=kwargs.get("max_tokens", settings.llm.max_tokens),
            system=system_msg,
            messages=chat_messages
        )
        
        return LLMResult(
            text=response.content[0].text,
            model=response.model,
            prompt_tokens=response.usage.input_tokens,
            completion_tokens=response.usage.output_tokens,
            total_tokens=response.usage.input_tokens + response.usage.output_tokens,
            finish_reason=response.stop_reason
        )
    
    async def _stream_anthropic(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream using Anthropic"""
        # Extract system message
        system_msg = ""
        chat_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_msg = msg["content"]
            else:
                chat_messages.append(msg)
        
        async with self.client.messages.stream(
            model=kwargs.get("model", self.model_name),
            max_tokens=kwargs.get("max_tokens", settings.llm.max_tokens),
            system=system_msg,
            messages=chat_messages
        ) as stream:
            async for text in stream.text_stream:
                yield text
    
    async def _generate_custom(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> LLMResult:
        """Generate using custom endpoint"""
        async with self.client.post(
            settings.llm.api_base,
            json={
                "model": kwargs.get("model", self.model_name),
                "messages": messages,
                "max_tokens": kwargs.get("max_tokens", settings.llm.max_tokens),
                "temperature": kwargs.get("temperature", settings.llm.temperature),
                "stream": False
            },
            headers={"Authorization": f"Bearer {settings.llm.api_key}"}
        ) as response:
            data = await response.json()
            
            return LLMResult(
                text=data.get("choices", [{}])[0].get("message", {}).get("content", ""),
                model=data.get("model", self.model_name),
                prompt_tokens=data.get("usage", {}).get("prompt_tokens", 0),
                completion_tokens=data.get("usage", {}).get("completion_tokens", 0),
                total_tokens=data.get("usage", {}).get("total_tokens", 0)
            )
    
    async def _stream_custom(
        self,
        messages: List[Dict[str, str]],
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream using custom endpoint"""
        async with self.client.post(
            settings.llm.api_base,
            json={
                "model": kwargs.get("model", self.model_name),
                "messages": messages,
                "max_tokens": kwargs.get("max_tokens", settings.llm.max_tokens),
                "temperature": kwargs.get("temperature", settings.llm.temperature),
                "stream": True
            },
            headers={"Authorization": f"Bearer {settings.llm.api_key}"}
        ) as response:
            async for line in response.content:
                line = line.decode().strip()
                if line.startswith("data: "):
                    import json
                    try:
                        data = json.loads(line[6:])
                        content = data.get("choices", [{}])[0].get("delta", {}).get("content", "")
                        if content:
                            yield content
                    except json.JSONDecodeError:
                        continue


# Text buffer for TTS optimization
class TextBuffer:
    """
    Buffer for optimizing text chunks for TTS
    Ensures complete sentences/phrases are sent to TTS
    """
    
    def __init__(self, min_length: int = 10, max_length: int = 100):
        self.buffer = ""
        self.min_length = min_length
        self.max_length = max_length
        self.sentence_endings = "。！？.!?，,；;："
        
    def add(self, text: str) -> List[str]:
        """Add text and return complete chunks"""
        self.buffer += text
        chunks = []
        
        while len(self.buffer) >= self.min_length:
            # Find best split point
            split_point = -1
            
            # Look for sentence endings
            for i, char in enumerate(self.buffer[:self.max_length]):
                if char in self.sentence_endings:
                    split_point = i + 1
            
            if split_point > 0:
                chunks.append(self.buffer[:split_point])
                self.buffer = self.buffer[split_point:]
            elif len(self.buffer) >= self.max_length:
                # Force split at max length
                chunks.append(self.buffer[:self.max_length])
                self.buffer = self.buffer[self.max_length:]
            else:
                break
        
        return chunks
    
    def flush(self) -> Optional[str]:
        """Flush remaining buffer"""
        if self.buffer:
            result = self.buffer
            self.buffer = ""
            return result
        return None
    
    def clear(self):
        """Clear buffer"""
        self.buffer = ""


# Singleton instance
llm_service = LLMService()
