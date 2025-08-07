import os
from typing import List, Optional
from pydantic_settings import BaseSettings
from models.audio_models import STTEngine


class Settings(BaseSettings):
    """Configuration settings for Hindi Audio Processor"""
    
    # Project Settings
    PROJECT_NAME: str = "Hindi Audio Call Processor"
    VERSION: str = "1.0.0"
    
    # Directory Paths
    RECORDINGS_DIR: str = "hindi_audio_processor/recordings"
    OUTPUTS_DIR: str = "hindi_audio_processor/outputs"
    
    # STT Engine Configuration
    PREFERRED_STT_ENGINE: STTEngine = STTEngine.DEEPGRAM
    FALLBACK_ENGINES: List[STTEngine] = [STTEngine.GOOGLE, STTEngine.AZURE]
    
    # Deepgram Configuration
    DEEPGRAM_API_KEY: Optional[str] = None
    DEEPGRAM_MODEL: str = "nova-2"
    DEEPGRAM_LANGUAGE: str = "hi"  # Hindi
    
    # Google Cloud Speech Configuration
    GOOGLE_APPLICATION_CREDENTIALS: Optional[str] = None
    GOOGLE_PROJECT_ID: Optional[str] = None
    GOOGLE_LANGUAGE_CODE: str = "hi-IN"
    
    # Azure Cognitive Services Configuration
    AZURE_SPEECH_KEY: Optional[str] = None
    AZURE_SPEECH_REGION: Optional[str] = None
    AZURE_LANGUAGE_CODE: str = "hi-IN"
    
    # OpenAI Whisper Configuration (Local/API)
    OPENAI_API_KEY: Optional[str] = None
    WHISPER_MODEL: str = "whisper-1"
    
    # AWS Bedrock Configuration (reusing from main project)
    AWS_REGION: Optional[str] = None
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    BEDROCK_MODEL: str = "anthropic.claude-3-5-sonnet-20241022-v2:0"
    
    # MongoDB Configuration (reusing from main project)
    MONGODB_URI: Optional[str] = None
    MONGODB_DB: str = "hindi_audio_analysis"
    
    # Processing Configuration
    MAX_AUDIO_DURATION: int = 3600  # 1 hour in seconds
    CHUNK_SIZE: int = 30  # seconds
    MAX_FILE_SIZE_MB: int = 100
    SUPPORTED_FORMATS: List[str] = ["mp3", "wav", "m4a", "flac", "ogg"]
    
    # Analysis Configuration
    SUMMARY_POINTS: int = 5
    ANALYSIS_LANGUAGE: str = "hindi"
    ENABLE_SENTIMENT_ANALYSIS: bool = True
    
    # Logging Configuration
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "hindi_audio_processor/logs/processor.log"
    
    # Performance Configuration
    MAX_CONCURRENT_PROCESSES: int = 3
    ENABLE_PARALLEL_PROCESSING: bool = True
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"  # Ignore extra fields not defined in the model


# Create settings instance
settings = Settings()


# Validation function to check required configurations
def validate_settings() -> List[str]:
    """Validate that required settings are configured"""
    errors = []
    
    # Check STT Engine Configurations
    if settings.PREFERRED_STT_ENGINE == STTEngine.DEEPGRAM and not settings.DEEPGRAM_API_KEY:
        errors.append("DEEPGRAM_API_KEY is required when using Deepgram as preferred STT engine")
    
    if STTEngine.GOOGLE in settings.FALLBACK_ENGINES and not settings.GOOGLE_APPLICATION_CREDENTIALS:
        errors.append("GOOGLE_APPLICATION_CREDENTIALS is required when using Google STT")
    
    if STTEngine.AZURE in settings.FALLBACK_ENGINES and (not settings.AZURE_SPEECH_KEY or not settings.AZURE_SPEECH_REGION):
        errors.append("AZURE_SPEECH_KEY and AZURE_SPEECH_REGION are required when using Azure STT")
    
    if STTEngine.WHISPER in settings.FALLBACK_ENGINES and not settings.OPENAI_API_KEY:
        errors.append("OPENAI_API_KEY is required when using OpenAI Whisper")
    
    # Check AWS Bedrock Configuration
    if not all([settings.AWS_REGION, settings.AWS_ACCESS_KEY_ID, settings.AWS_SECRET_ACCESS_KEY]):
        errors.append("AWS credentials (AWS_REGION, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY) are required for analysis")
    
    # Check Directory Existence
    os.makedirs(settings.RECORDINGS_DIR, exist_ok=True)
    os.makedirs(settings.OUTPUTS_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(settings.LOG_FILE), exist_ok=True)
    
    return errors


# Environment-specific configurations
class DevelopmentSettings(Settings):
    """Development environment settings"""
    LOG_LEVEL: str = "DEBUG"
    ENABLE_PARALLEL_PROCESSING: bool = False
    MAX_CONCURRENT_PROCESSES: int = 1


class ProductionSettings(Settings):
    """Production environment settings"""
    LOG_LEVEL: str = "INFO"
    ENABLE_PARALLEL_PROCESSING: bool = True
    MAX_CONCURRENT_PROCESSES: int = 5


# Get settings based on environment
def get_settings() -> Settings:
    """Get settings based on environment"""
    env = os.getenv("ENVIRONMENT", "development").lower()
    
    if env == "production":
        return ProductionSettings()
    else:
        return DevelopmentSettings()