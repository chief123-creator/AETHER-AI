"""
Groq LLM provider implementation.
Uses the Groq API for ultra-fast inference.
"""

import asyncio
from typing import List, Optional, AsyncGenerator
from groq import Groq, AsyncGroq
from groq.types.chat import ChatCompletion

from src.tools.llm.base import BaseLLMProvider, Message, MessageRole, LLMResponse
from src.utils.logger import get_logger

logger = get_logger(__name__)


class GroqProvider(BaseLLMProvider):
    """
    Groq LLM provider.
    
    Supported models:
    - llama-3.3-70b-versatile
    - llama-3.1-8b-instant
    - mixtral-8x7b-32768
    - gemma2-9b-it
    """
    
    SUPPORTED_MODELS = [
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "mixtral-8x7b-32768",
        "gemma2-9b-it",
        "qwen-2.5-32b"
    ]
    
    def __init__(self, api_key: str, model: str = "llama-3.3-70b-versatile", **kwargs):
        if model not in self.SUPPORTED_MODELS:
            logger.warning(f"Model {model} not in known supported models: {self.SUPPORTED_MODELS}")
        
        super().__init__(api_key, model, **kwargs)
        logger.info(f"GroqProvider initialized with model: {self.model}")
    
    def _setup_client(self):
        """Initialize Groq clients."""
        self.sync_client = Groq(api_key=self.api_key)
        self.async_client = AsyncGroq(api_key=self.api_key)
    
    async def generate(
        self,
        messages: List[Message],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs
    ) -> LLMResponse:
        """
        Generate a response using Groq.
        """
        try:
            formatted_messages = [msg.to_dict() for msg in messages]
            
            logger.debug(f"Sending request to Groq: {len(messages)} messages, "
                        f"temp={temperature}, max_tokens={max_tokens}")
            
            # Run synchronous client in thread pool (Groq doesn't have full async yet)
            response = await asyncio.to_thread(
                self.sync_client.chat.completions.create,
                model=self.model,
                messages=formatted_messages,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )
            
            return self._parse_response(response)
            
        except Exception as e:
            logger.error(f"Groq API error: {e}")
            raise
    
    async def generate_stream(
        self,
        messages: List[Message],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """
        Stream a response from Groq.
        """
        try:
            formatted_messages = [msg.to_dict() for msg in messages]
            
            logger.debug(f"Streaming from Groq: {len(messages)} messages")
            
            stream = self.sync_client.chat.completions.create(
                model=self.model,
                messages=formatted_messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                **kwargs
            )
            
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            logger.error(f"Groq streaming error: {e}")
            raise
    
    def _parse_response(self, response: ChatCompletion) -> LLMResponse:
        """Parse Groq response into LLMResponse."""
        return LLMResponse(
            content=response.choices[0].message.content,
            model=response.model,
            usage={
                "prompt_tokens": response.usage.prompt_tokens,
                "completion_tokens": response.usage.completion_tokens,
                "total_tokens": response.usage.total_tokens
            },
            finish_reason=response.choices[0].finish_reason,
            raw_response=response
        )
    
    @property
    def provider_name(self) -> str:
        return "groq"
    
    @property
    def supported_models(self) -> List[str]:
        return self.SUPPORTED_MODELS


__all__ = ["GroqProvider"]