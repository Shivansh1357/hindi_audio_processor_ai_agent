"""
Hindi Audio Call Processor

A specialized service for processing Hindi audio call recordings to extract insights
and generate analysis including 5-point summaries and call disposition ratings.

Features:
- Multi-engine Speech-to-Text (Deepgram, Google, Azure, Whisper)
- Hindi language support with advanced analysis
- 5-point call summarization
- Call disposition analysis and ratings
- Batch processing capabilities
- Multiple output formats (JSON, CSV, XML)

Usage:
    from hindi_audio_processor.services.processor import create_hindi_audio_processor
    
    processor = create_hindi_audio_processor()
    result = await processor.process_audio_file("recordings/call_001.mp3")
    
    print(result.summary.key_points)  # 5-point summary
    print(result.disposition.disposition_type)  # Call disposition
"""

__version__ = "1.0.0"
__author__ = "Quansys AI"
__email__ = "support@quansys.ai"

from hindi_audio_processor.services.processor import create_hindi_audio_processor
from hindi_audio_processor.models.audio_models import (
    ProcessingResult, CallSummary, CallDisposition, STTEngine
)
from hindi_audio_processor.config.settings import settings

__all__ = [
    "create_hindi_audio_processor",
    "ProcessingResult", 
    "CallSummary", 
    "CallDisposition", 
    "STTEngine",
    "settings"
]