"""Gemini API service for search functionality with Google Search grounding using the new google-genai SDK."""
from google import genai
from google.genai import types
from typing import Optional
from app.config import settings
import logging

logger = logging.getLogger(__name__)


class GeminiService:
    """Service for interacting with Gemini API with Google Search grounding using the new google-genai SDK."""
    
    def __init__(self):
        """Initialize Gemini service with API key."""
        if not settings.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is not set in environment variables")
        
        # Initialize the new Google GenAI Client
        logger.info(f"Initializing Gemini Client with version: {settings.GEMINI_API_VERSION}")
        self.client = genai.Client(
            api_key=settings.GEMINI_API_KEY,
            http_options={'api_version': settings.GEMINI_API_VERSION}
        )
        self.model_name = settings.GEMINI_MODEL
        
        # Configure the search tool
        self.search_tool = types.Tool(
            google_search=types.GoogleSearch()
        )
        
        logger.info(f"Initialized Gemini GenAI service with model: {self.model_name}")
    
    def search(self, query: str) -> str:
        """
        Search the internet using Gemini API with Google Search grounding.
        
        Args:
            query: The search query/question
            
        Returns:
            Response text from Gemini with search results
        """
        try:
            logger.info(f"Performing grounded search for: {query[:50]}...")
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=query,
                config=types.GenerateContentConfig(
                    tools=[self.search_tool],
                    temperature=0.7,
                    top_p=0.8,
                    top_k=40,
                )
            )
            
            if response.text:
                return response.text
            else:
                return "I'm sorry, I couldn't retrieve a proper search response. Please try again."
                
        except Exception as e:
            logger.error(f"Error in Gemini search: {str(e)}", exc_info=True)
            raise Exception(f"Failed to search: {str(e)}")
    
    def generate_response(self, query: str, system_prompt: Optional[str] = None) -> str:
        """
        Generate a response using Gemini API with optional system prompt.
        
        Args:
            query: User query
            system_prompt: Optional system prompt to guide the response
            
        Returns:
            Generated response text
        """
        try:
            full_query = f"{system_prompt}\n\nUser Question: {query}" if system_prompt else query
            
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=full_query,
                config=types.GenerateContentConfig(
                    temperature=0.7,
                    top_p=0.8,
                    top_k=40,
                )
            )
            
            if response.text:
                return response.text
            else:
                return "I'm sorry, I couldn't generate a proper response. Please try again."
                
        except Exception as e:
            logger.error(f"Error in Gemini response generation: {str(e)}", exc_info=True)
            raise Exception(f"Failed to generate response: {str(e)}")


# Lazy global instance
_gemini_service_instance = None


def get_gemini_service() -> GeminiService:
    """Get or create Gemini service instance (lazy initialization)."""
    global _gemini_service_instance
    if _gemini_service_instance is None:
        _gemini_service_instance = GeminiService()
    return _gemini_service_instance

