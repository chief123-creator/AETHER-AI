class AetherError(Exception):
    """Base exception for all Aether-specific errors."""
    pass

class APIKeyError(AetherError):
    """Raised when a required API key is missing or invalid."""
    pass
