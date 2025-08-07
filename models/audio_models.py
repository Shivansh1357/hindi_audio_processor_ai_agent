from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class STTEngine(str, Enum):
    """Supported Speech-to-Text engines"""
    DEEPGRAM = "deepgram"
    GOOGLE = "google"
    AZURE = "azure"
    WHISPER = "whisper"


class CallDispositionType(str, Enum):
    """Call disposition categories"""
    INTERESTED = "interested"
    NOT_INTERESTED = "not_interested" 
    CALLBACK_REQUESTED = "callback_requested"
    WRONG_NUMBER = "wrong_number"
    BUSY = "busy"
    NO_ANSWER = "no_answer"
    QUALIFIED_LEAD = "qualified_lead"
    UNQUALIFIED_LEAD = "unqualified_lead"
    EXISTING_CUSTOMER = "existing_customer"
    COMPLAINT = "complaint"
    INFORMATION_REQUEST = "information_request"


class STTResult(BaseModel):
    """Speech-to-Text result model"""
    transcript: str = Field(description="The transcribed text in Hindi")
    confidence: float = Field(description="Confidence score (0-1)")
    language_detected: str = Field(description="Detected language code")
    engine_used: STTEngine = Field(description="STT engine that was used")
    processing_time: float = Field(description="Time taken for transcription in seconds")
    word_count: int = Field(description="Number of words in transcript")
    metadata: Dict[str, Any] = Field(default_factory=dict)


class CallSummary(BaseModel):
    """5-point call summary model"""
    key_points: List[str] = Field(
        description="Top 5 key discussion points from the call",
        max_items=5,
        min_items=1
    )
    customer_intent: str = Field(description="Primary intent or purpose of the customer's call")
    agent_response: str = Field(description="Summary of how the agent handled the call")
    outcome: str = Field(description="Final outcome or result of the call")
    next_steps: Optional[str] = Field(default=None, description="Any follow-up actions required")


class CallDisposition(BaseModel):
    """Call disposition analysis model"""
    disposition_type: CallDispositionType = Field(description="Primary disposition category")
    confidence_score: float = Field(
        description="Confidence in disposition analysis (0-1)",
        ge=0.0,
        le=1.0
    )
    customer_satisfaction: int = Field(
        description="Customer satisfaction rating (1-5)",
        ge=1,
        le=5
    )
    agent_performance: int = Field(
        description="Agent performance rating (1-5)", 
        ge=1,
        le=5
    )
    call_quality: int = Field(
        description="Overall call quality rating (1-5)",
        ge=1,
        le=5
    )
    reasons: List[str] = Field(
        description="Specific reasons supporting the disposition",
        max_items=3
    )
    sentiment_analysis: Dict[str, float] = Field(
        description="Sentiment scores for different aspects",
        default_factory=dict
    )


class ProcessingResult(BaseModel):
    """Final processing result combining all analysis"""
    file_name: str = Field(description="Name of the processed audio file")
    file_path: str = Field(description="Path to the audio file")
    processing_timestamp: datetime = Field(default_factory=datetime.now)
    
    # STT Results
    stt_result: STTResult = Field(description="Speech-to-text conversion result")
    
    # Analysis Results
    summary: CallSummary = Field(description="5-point call summary")
    disposition: CallDisposition = Field(description="Call disposition analysis")
    matchmaking_analysis: Optional[Any] = Field(default=None, description="Detailed matchmaking analysis")
    
    # Processing Metadata
    total_processing_time: float = Field(description="Total time for complete processing")
    audio_duration: float = Field(description="Duration of audio file in seconds")
    success: bool = Field(description="Whether processing completed successfully")
    errors: List[str] = Field(default_factory=list, description="Any errors encountered")


class ProcessingConfig(BaseModel):
    """Configuration for audio processing"""
    preferred_stt_engine: STTEngine = Field(default=STTEngine.DEEPGRAM)
    fallback_engines: List[STTEngine] = Field(default_factory=lambda: [STTEngine.GOOGLE, STTEngine.AZURE])
    
    # STT Configuration
    enable_punctuation: bool = Field(default=True)
    enable_profanity_filter: bool = Field(default=False)
    language_code: str = Field(default="hi-IN")  # Hindi (India)
    
    # Analysis Configuration
    summary_language: str = Field(default="hindi", description="Language for summary output")
    analysis_model: str = Field(default="claude-3-5-sonnet-20241022")
    
    # Processing Configuration
    max_audio_duration: int = Field(default=3600, description="Maximum audio duration in seconds")
    chunk_size: int = Field(default=30, description="Audio chunk size for processing")
    
    # Output Configuration
    save_transcripts: bool = Field(default=True)
    save_analysis: bool = Field(default=True)
    output_format: str = Field(default="json", description="Output format (json, csv, xml)")


class AudioFileInfo(BaseModel):
    """Audio file information"""
    file_path: str
    file_name: str
    file_size: int  # in bytes
    duration: float  # in seconds
    format: str  # file format (mp3, wav, etc.)
    sample_rate: Optional[int] = None
    channels: Optional[int] = None
    bitrate: Optional[int] = None