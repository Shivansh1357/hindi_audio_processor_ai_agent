import os
import asyncio
import aiofiles
import time
from typing import Dict, Any, Optional, List
from pathlib import Path
import logging
from abc import ABC, abstractmethod

# Audio processing
import librosa
import soundfile as sf

# STT Services
from deepgram import DeepgramClient, PrerecordedOptions, FileSource
import openai
from google.cloud import speech
import azure.cognitiveservices.speech as speechsdk

from models.audio_models import STTResult, STTEngine, AudioFileInfo
from config.settings import settings

logger = logging.getLogger(__name__)


class BaseSTTService(ABC):
    """Abstract base class for STT services"""
    
    def __init__(self, engine: STTEngine):
        self.engine = engine
    
    @abstractmethod
    async def transcribe_audio(self, audio_file_path: str) -> STTResult:
        """Transcribe audio file to text"""
        pass
    
    def _get_audio_info(self, audio_file_path: str) -> AudioFileInfo:
        """Get audio file information"""
        try:
            # Load audio to get metadata
            y, sr = librosa.load(audio_file_path, sr=None)
            duration = librosa.get_duration(y=y, sr=sr)
            
            file_path = Path(audio_file_path)
            file_size = file_path.stat().st_size
            
            return AudioFileInfo(
                file_path=str(file_path),
                file_name=file_path.name,
                file_size=file_size,
                duration=duration,
                format=file_path.suffix.lower().replace('.', ''),
                sample_rate=sr,
                channels=1 if len(y.shape) == 1 else y.shape[0]
            )
        except Exception as e:
            logger.error(f"Error getting audio info: {str(e)}")
            raise


class DeepgramSTTService(BaseSTTService):
    """Deepgram Speech-to-Text service for Hindi"""
    
    def __init__(self):
        super().__init__(STTEngine.DEEPGRAM)
        if not settings.DEEPGRAM_API_KEY:
            raise ValueError("DEEPGRAM_API_KEY is required for Deepgram STT service")
        
        self.client = DeepgramClient(settings.DEEPGRAM_API_KEY)
    
    async def transcribe_audio(self, audio_file_path: str) -> STTResult:
        """Transcribe audio using Deepgram"""
        start_time = time.time()
        
        try:
            audio_info = self._get_audio_info(audio_file_path)
            
            # Read audio file
            with open(audio_file_path, "rb") as audio_file:
                buffer_data = audio_file.read()
            
            payload: FileSource = {
                "buffer": buffer_data,
            }
            
            # Configure options for Hindi language (using correct model for base tier)
            options = PrerecordedOptions(
                model="general",  # Use "general" model for Hindi (base tier)
                language=settings.DEEPGRAM_LANGUAGE,
                smart_format=True,
                punctuate=True,
                diarize=True,  # Speaker separation
                utterances=True
                # Note: sentiment and summarize not supported for Hindi
            )
            
            response = self.client.listen.prerecorded.v("1").transcribe_file(payload, options)
            
            # Extract transcript
            transcript = ""
            confidence = 0.0
            
            if response.results and response.results.channels:
                channel = response.results.channels[0]
                if channel.alternatives:
                    alt = channel.alternatives[0]
                    transcript = alt.transcript
                    confidence = alt.confidence or 0.0
            
            processing_time = time.time() - start_time
            
            return STTResult(
                transcript=transcript,
                confidence=confidence,
                language_detected=settings.DEEPGRAM_LANGUAGE,
                engine_used=self.engine,
                processing_time=processing_time,
                word_count=len(transcript.split()) if transcript else 0,
                metadata={
                    "audio_duration": audio_info.duration,
                    "model_used": settings.DEEPGRAM_MODEL,
                    "diarization": response.results.channels[0].alternatives[0].words if response.results.channels else [],
                    "sentiment": getattr(response.results, 'sentiment', None),
                    "summary": getattr(response.results, 'summary', None)
                }
            )
            
        except Exception as e:
            logger.error(f"Deepgram transcription error: {str(e)}")
            raise


class GoogleSTTService(BaseSTTService):
    """Google Cloud Speech-to-Text service for Hindi"""
    
    def __init__(self):
        super().__init__(STTEngine.GOOGLE)
        if not settings.GOOGLE_APPLICATION_CREDENTIALS:
            raise ValueError("GOOGLE_APPLICATION_CREDENTIALS is required for Google STT service")
        
        self.client = speech.SpeechClient()
    
    async def transcribe_audio(self, audio_file_path: str) -> STTResult:
        """Transcribe audio using Google Cloud Speech"""
        start_time = time.time()
        
        try:
            audio_info = self._get_audio_info(audio_file_path)
            
            # Convert audio to WAV format if needed (Google prefers WAV)
            if audio_info.format != 'wav':
                wav_path = audio_file_path.replace(f'.{audio_info.format}', '_converted.wav')
                y, sr = librosa.load(audio_file_path, sr=16000)  # Google prefers 16kHz
                sf.write(wav_path, y, sr)
                audio_file_path = wav_path
            
            # Read audio file
            with open(audio_file_path, "rb") as audio_file:
                content = audio_file.read()
            
            audio = speech.RecognitionAudio(content=content)
            config = speech.RecognitionConfig(
                encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
                sample_rate_hertz=16000,
                language_code=settings.GOOGLE_LANGUAGE_CODE,
                enable_automatic_punctuation=True,
                enable_speaker_diarization=True,
                diarization_speaker_count=2,  # Assuming customer-agent conversation
                model="latest_long",
                use_enhanced=True
            )
            
            response = self.client.recognize(config=config, audio=audio)
            
            # Extract transcript and confidence
            transcript = ""
            confidence = 0.0
            
            if response.results:
                for result in response.results:
                    if result.alternatives:
                        alt = result.alternatives[0]
                        transcript += alt.transcript + " "
                        confidence = max(confidence, alt.confidence)
            
            transcript = transcript.strip()
            processing_time = time.time() - start_time
            
            # Clean up converted file if created
            if audio_file_path.endswith('_converted.wav'):
                os.remove(audio_file_path)
            
            return STTResult(
                transcript=transcript,
                confidence=confidence,
                language_detected=settings.GOOGLE_LANGUAGE_CODE,
                engine_used=self.engine,
                processing_time=processing_time,
                word_count=len(transcript.split()) if transcript else 0,
                metadata={
                    "audio_duration": audio_info.duration,
                    "model_used": "latest_long",
                    "speaker_diarization": len(response.results) > 1
                }
            )
            
        except Exception as e:
            logger.error(f"Google STT transcription error: {str(e)}")
            raise


class AzureSTTService(BaseSTTService):
    """Azure Cognitive Services Speech-to-Text for Hindi"""
    
    def __init__(self):
        super().__init__(STTEngine.AZURE)
        if not settings.AZURE_SPEECH_KEY or not settings.AZURE_SPEECH_REGION:
            raise ValueError("AZURE_SPEECH_KEY and AZURE_SPEECH_REGION are required for Azure STT service")
        
        self.speech_config = speechsdk.SpeechConfig(
            subscription=settings.AZURE_SPEECH_KEY,
            region=settings.AZURE_SPEECH_REGION
        )
        self.speech_config.speech_recognition_language = settings.AZURE_LANGUAGE_CODE
    
    async def transcribe_audio(self, audio_file_path: str) -> STTResult:
        """Transcribe audio using Azure Cognitive Services"""
        start_time = time.time()
        
        try:
            audio_info = self._get_audio_info(audio_file_path)
            
            # Convert to WAV if needed
            if audio_info.format != 'wav':
                wav_path = audio_file_path.replace(f'.{audio_info.format}', '_converted.wav')
                y, sr = librosa.load(audio_file_path, sr=16000)
                sf.write(wav_path, y, sr)
                audio_file_path = wav_path
            
            audio_input = speechsdk.AudioConfig(filename=audio_file_path)
            speech_recognizer = speechsdk.SpeechRecognizer(
                speech_config=self.speech_config,
                audio_config=audio_input
            )
            
            # Perform recognition
            result = speech_recognizer.recognize_once()
            
            transcript = ""
            confidence = 0.0
            
            if result.reason == speechsdk.ResultReason.RecognizedSpeech:
                transcript = result.text
                confidence = 0.9  # Azure doesn't provide confidence scores easily
            elif result.reason == speechsdk.ResultReason.NoMatch:
                logger.warning("No speech could be recognized")
            elif result.reason == speechsdk.ResultReason.Canceled:
                cancellation = result.cancellation_details
                logger.error(f"Speech recognition canceled: {cancellation.reason}")
                if cancellation.reason == speechsdk.CancellationReason.Error:
                    logger.error(f"Error details: {cancellation.error_details}")
            
            processing_time = time.time() - start_time
            
            # Clean up converted file if created
            if audio_file_path.endswith('_converted.wav'):
                os.remove(audio_file_path)
            
            return STTResult(
                transcript=transcript,
                confidence=confidence,
                language_detected=settings.AZURE_LANGUAGE_CODE,
                engine_used=self.engine,
                processing_time=processing_time,
                word_count=len(transcript.split()) if transcript else 0,
                metadata={
                    "audio_duration": audio_info.duration,
                    "result_reason": str(result.reason)
                }
            )
            
        except Exception as e:
            logger.error(f"Azure STT transcription error: {str(e)}")
            raise


class WhisperSTTService(BaseSTTService):
    """OpenAI Whisper Speech-to-Text service for Hindi"""
    
    def __init__(self):
        super().__init__(STTEngine.WHISPER)
        if not settings.OPENAI_API_KEY:
            raise ValueError("OPENAI_API_KEY is required for Whisper STT service")
        
        openai.api_key = settings.OPENAI_API_KEY
    
    async def transcribe_audio(self, audio_file_path: str) -> STTResult:
        """Transcribe audio using OpenAI Whisper"""
        start_time = time.time()
        
        try:
            audio_info = self._get_audio_info(audio_file_path)
            
            with open(audio_file_path, "rb") as audio_file:
                response = openai.Audio.transcribe(
                    model=settings.WHISPER_MODEL,
                    file=audio_file,
                    language="hi",  # Hindi
                    response_format="verbose_json",
                    temperature=0.1
                )
            
            transcript = response.get("text", "")
            confidence = 0.85  # Whisper doesn't provide confidence scores, using default
            
            processing_time = time.time() - start_time
            
            return STTResult(
                transcript=transcript,
                confidence=confidence,
                language_detected="hi",
                engine_used=self.engine,
                processing_time=processing_time,
                word_count=len(transcript.split()) if transcript else 0,
                metadata={
                    "audio_duration": audio_info.duration,
                    "model_used": settings.WHISPER_MODEL,
                    "segments": response.get("segments", [])
                }
            )
            
        except Exception as e:
            logger.error(f"Whisper transcription error: {str(e)}")
            raise


class STTManager:
    """Manager class to handle multiple STT engines with fallback"""
    
    def __init__(self):
        self.services: Dict[STTEngine, BaseSTTService] = {}
        self._initialize_services()
    
    def _initialize_services(self):
        """Initialize available STT services"""
        # Initialize preferred engine
        try:
            if settings.PREFERRED_STT_ENGINE == STTEngine.DEEPGRAM:
                self.services[STTEngine.DEEPGRAM] = DeepgramSTTService()
            elif settings.PREFERRED_STT_ENGINE == STTEngine.GOOGLE:
                self.services[STTEngine.GOOGLE] = GoogleSTTService()
            elif settings.PREFERRED_STT_ENGINE == STTEngine.AZURE:
                self.services[STTEngine.AZURE] = AzureSTTService()
            elif settings.PREFERRED_STT_ENGINE == STTEngine.WHISPER:
                self.services[STTEngine.WHISPER] = WhisperSTTService()
        except Exception as e:
            logger.warning(f"Failed to initialize preferred STT engine {settings.PREFERRED_STT_ENGINE}: {str(e)}")
        
        # Initialize fallback engines
        for engine in settings.FALLBACK_ENGINES:
            if engine not in self.services:
                try:
                    if engine == STTEngine.DEEPGRAM:
                        self.services[engine] = DeepgramSTTService()
                    elif engine == STTEngine.GOOGLE:
                        self.services[engine] = GoogleSTTService()
                    elif engine == STTEngine.AZURE:
                        self.services[engine] = AzureSTTService()
                    elif engine == STTEngine.WHISPER:
                        self.services[engine] = WhisperSTTService()
                except Exception as e:
                    logger.warning(f"Failed to initialize fallback STT engine {engine}: {str(e)}")
    
    async def transcribe_audio(self, audio_file_path: str, preferred_engine: Optional[STTEngine] = None) -> STTResult:
        """Transcribe audio with fallback mechanism"""
        engines_to_try = []
        
        # Start with preferred engine if specified
        if preferred_engine and preferred_engine in self.services:
            engines_to_try.append(preferred_engine)
        
        # Add default preferred engine
        if settings.PREFERRED_STT_ENGINE in self.services:
            engines_to_try.append(settings.PREFERRED_STT_ENGINE)
        
        # Add fallback engines
        for engine in settings.FALLBACK_ENGINES:
            if engine in self.services and engine not in engines_to_try:
                engines_to_try.append(engine)
        
        last_error = None
        
        for engine in engines_to_try:
            try:
                logger.info(f"Attempting transcription with {engine}")
                service = self.services[engine]
                result = await service.transcribe_audio(audio_file_path)
                
                # Check if transcription was successful
                if result.transcript and len(result.transcript.strip()) > 0:
                    logger.info(f"Successfully transcribed with {engine}")
                    return result
                else:
                    logger.warning(f"Empty transcription from {engine}, trying next engine")
                    
            except Exception as e:
                last_error = e
                logger.error(f"Transcription failed with {engine}: {str(e)}")
                continue
        
        # If all engines failed, raise the last error
        if last_error:
            raise last_error
        else:
            raise RuntimeError("No STT engines are available or all engines failed")
    
    def get_available_engines(self) -> List[STTEngine]:
        """Get list of available/initialized STT engines"""
        return list(self.services.keys())


# Factory function to create STT manager
def create_stt_manager() -> STTManager:
    """Factory function to create and return STT manager"""
    return STTManager()