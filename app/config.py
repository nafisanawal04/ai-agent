"""Configuration and environment settings."""
import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    """Application settings."""
    
    def __init__(self):
        # API Keys
        self.GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
        
        # Model Configuration
        # Valid model names for generateContent: gemini-2.5-flash, gemini-2.5-pro, gemini-2.0-flash, gemini-1.5-flash
        self.GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        # Valid model for Live API (matches Google AI Studio dashboard)
        self.GEMINI_LIVE_MODEL: str = os.getenv("GEMINI_LIVE_MODEL", "gemini-2.5-flash-native-audio-dialog")
        # API version for standard models (v1alpha for latest features)
        self.GEMINI_API_VERSION: str = os.getenv("GEMINI_API_VERSION", "v1alpha")
        # API version for Live API (must be v1beta per documentation)
        self.GEMINI_LIVE_API_VERSION: str = os.getenv("GEMINI_LIVE_API_VERSION", "v1beta")
        
        # Server Configuration
        self.API_HOST: str = os.getenv("API_HOST", "0.0.0.0")
        self.API_PORT: int = int(os.getenv("API_PORT", "8000"))
        self.DEBUG: bool = os.getenv("DEBUG", "False").lower() == "true"
        
        # CORS Configuration
        cors_origins_str = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:8000")
        self.CORS_ORIGINS: list = cors_origins_str.split(",") if cors_origins_str else []
        
        # Data Directories
        self.DATA_DIR: str = os.getenv("DATA_DIR", "data")
        self.UPLOADS_DIR: str = os.path.join(self.DATA_DIR, "uploads")


settings = Settings()

