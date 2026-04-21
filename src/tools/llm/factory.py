"""
LLM provider factory.
Creates the appropriate provider based on configuration.
"""

from typing import Optional
from src.tools.llm.base import BaseLLMProvider
from src.tools.llm.groq_client import GroqProvider
from src.core.config import config
from src.utils.logger import get_logger

logger = get_logger(__name__)


class LLMFactory:
    """
    Factory for creating LLM providers.
    """
    
    _providers = {
        "groq": GroqProvider,
        # Add more providers as needed
    }
    
    @classmethod
    def create(
        cls,
        provider: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs
    ) -> BaseLLMProvider:
        """
        Create an LLM provider instance.
        
        Args:
            provider: Provider name (groq, google, mistral)
            api_key: API key (uses config if not provided)
            model: Model name (uses config default if not provided)
            **kwargs: Additional provider-specific arguments
            
        Returns:
            Configured LLM provider
        """
        # Use config defaults if not specified
        provider = provider or config.config.llm.provider
        model = model or config.config.llm.model
        api_key = api_key or config.api_keys.get(provider)
        
        if not api_key:
            raise ValueError(f"No API key found for provider: {provider}")
        
        if provider not in cls._providers:
            raise ValueError(f"Unknown provider: {provider}. "
                           f"Available: {list(cls._providers.keys())}")
        
        provider_class = cls._providers[provider]
        
        logger.info(f"Creating LLM provider: {provider} with model: {model}")
        
        return provider_class(
            api_key=api_key,
            model=model,
            **kwargs
        )
    
    @classmethod
    def get_default(cls) -> BaseLLMProvider:
        """
        Get the default LLM provider based on configuration.
        """
        return cls.create()
    
    @classmethod
    def register_provider(cls, name: str, provider_class: type):
        """
        Register a new provider.
        
        Args:
            name: Provider name
            provider_class: Provider class (must inherit BaseLLMProvider)
        """
        if not issubclass(provider_class, BaseLLMProvider):
            raise TypeError(f"{provider_class} must inherit from BaseLLMProvider")
        
        cls._providers[name] = provider_class
        logger.info(f"Registered LLM provider: {name}")


__all__ = ["LLMFactory"]