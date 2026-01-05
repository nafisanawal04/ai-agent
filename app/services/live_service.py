"""Live API service for real-time audio conversations with Gemini."""
import asyncio
import logging
from typing import Optional, AsyncIterator
from google import genai
from google.genai import types
from app.config import settings

logger = logging.getLogger(__name__)


class LiveService:
    """Service for Live API with native audio support."""
    
    def __init__(self):
        """Initialize Live API service."""
        if not settings.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is not set in environment variables")
        
        # Create client with Live API version configuration (must be v1beta)
        http_options = types.HttpOptions(
            api_version=settings.GEMINI_LIVE_API_VERSION
        )
        self.client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options=http_options
        )
        self.model = settings.GEMINI_LIVE_MODEL or settings.GEMINI_MODEL
        logger.info(f"Live API service initialized with model: {self.model}")
        logger.info(f"Using API version: {settings.GEMINI_LIVE_API_VERSION}")
    
    def create_session(
        self, 
        system_instruction: Optional[str] = None,
        response_modalities: list = None
    ):
        """
        Create a Live API session context manager.
        
        Args:
            system_instruction: System instruction for the model
            response_modalities: List of response modalities (e.g., ["AUDIO"])
            
        Returns:
            Async context manager for Live API session
        """
        logger.info(f"Creating Live API session with model: {self.model}")
        
        try:
            # For native-audio-dialog model, configure for AUDIO only
            # This model is designed for voice conversations, not text
            config_dict = {
                "response_modalities": ["AUDIO"]  # Audio-only model
            }
            
            logger.info(f"Configuring for audio-only mode: {config_dict}")
            live_config = types.LiveConnectConfig(**config_dict)
            
            return self.client.aio.live.connect(
                model=self.model,
                config=live_config
            )
        except Exception as e:
            logger.error(f"Error creating session: {e}")
            raise


# Global instance
_live_service_instance = None


def get_live_service() -> LiveService:
    """Get or create Live service instance (lazy initialization)."""
    global _live_service_instance
    if _live_service_instance is None:
        _live_service_instance = LiveService()
    return _live_service_instance

