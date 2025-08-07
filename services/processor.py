import os
import asyncio
import time
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
import logging

from models.audio_models import (
    ProcessingResult, ProcessingConfig, STTResult, AudioFileInfo,
    STTEngine, CallSummary, CallDisposition, CallDispositionType
)
from services.stt_service import create_stt_manager, STTManager
from services.matchmaking_analysis_service import create_matchmaking_analysis_service, MatchmakingAnalysisService
from config.settings import settings
from utils.file_utils import validate_audio_file, get_audio_duration
from utils.output_utils import save_processing_result

logger = logging.getLogger(__name__)


class HindiAudioProcessor:
    """Main processor for Hindi audio call recordings"""
    
    def __init__(self, config: Optional[ProcessingConfig] = None, output_language='english'):
        self.config = config or ProcessingConfig()
        self.output_language = output_language

        self.stt_manager: Optional[STTManager] = None
        self.analysis_service: Optional[CallInsightsService] = None
        self._initialize_services()
    
    def _initialize_services(self):
        """Initialize STT and analysis services"""
        try:
            self.stt_manager = create_stt_manager()
            self.analysis_service = create_matchmaking_analysis_service(output_language=self.output_language)
            logger.info("Services initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize services: {str(e)}")
            raise
    
    async def process_audio_file(
        self, 
        file_path: str,
        preferred_stt_engine: Optional[STTEngine] = None,
        save_results: bool = True
    ) -> ProcessingResult:
        """
        Process a single audio file
        
        Args:
            file_path: Path to the audio file
            preferred_stt_engine: Preferred STT engine to use
            save_results: Whether to save results to outputs directory
            
        Returns:
            ProcessingResult: Complete analysis results
        """
        start_time = time.time()
        errors = []
        
        try:
            logger.info(f"Starting processing for file: {file_path}")
            
            # Validate audio file
            if not await self._validate_audio_file(file_path):
                raise ValueError(f"Invalid audio file: {file_path}")
            
            # Get audio information
            audio_info = self._get_audio_file_info(file_path)
            logger.info(f"Audio duration: {audio_info.duration:.2f} seconds")
            
            # Step 1: Speech-to-Text
            logger.info("Step 1: Converting speech to text...")
            stt_result = await self._perform_stt(file_path, preferred_stt_engine)
            
            if not stt_result.transcript or len(stt_result.transcript.strip()) == 0:
                raise ValueError("Empty transcript received from STT")
            
            logger.info(f"STT completed. Transcript length: {len(stt_result.transcript)} characters")
            
            # Step 2: Generate Analysis
            logger.info("Step 2: Generating call analysis...")
            analysis_results = await self._perform_analysis(stt_result)
            
            # Create final result
            total_processing_time = time.time() - start_time
            
            result = ProcessingResult(
                file_name=Path(file_path).name,
                file_path=file_path,
                processing_timestamp=datetime.now(),
                stt_result=stt_result,
                summary=analysis_results["summary"],
                disposition=analysis_results["disposition"],
                matchmaking_analysis=analysis_results["matchmaking_analysis"],
                total_processing_time=total_processing_time,
                audio_duration=audio_info.duration,
                success=True,
                errors=errors
            )
            
            # Save results if requested
            if save_results:
                await self._save_results(result, analysis_results.get("insights", {}))
            
            logger.info(f"Processing completed successfully in {total_processing_time:.2f} seconds")
            return result
            
        except Exception as e:
            logger.error(f"Processing failed: {str(e)}")
            errors.append(str(e))
            
            # Return partial result in case of error
            return ProcessingResult(
                file_name=Path(file_path).name,
                file_path=file_path,
                processing_timestamp=datetime.now(),
                stt_result=STTResult(
                    transcript="",
                    confidence=0.0,
                    language_detected="",
                    engine_used=STTEngine.DEEPGRAM,
                    processing_time=0.0,
                    word_count=0
                ),
                summary=CallSummary(
                    key_points=["Processing failed"],
                    customer_intent="Unknown",
                    agent_response="Unknown",
                    outcome="Processing Error"
                ),
                disposition=CallDisposition(
                    disposition_type="information_request",
                    confidence_score=0.0,
                    customer_satisfaction=1,
                    agent_performance=1,
                    call_quality=1,
                    reasons=["Processing failed"]
                ),
                total_processing_time=time.time() - start_time,
                audio_duration=0.0,
                success=False,
                errors=errors
            )
    
    async def process_batch(
        self, 
        recordings_directory: Optional[str] = None,
        file_patterns: List[str] = None,
        max_concurrent: int = None
    ) -> List[ProcessingResult]:
        """
        Process multiple audio files in batch
        
        Args:
            recordings_directory: Directory containing audio files
            file_patterns: List of file patterns to match (e.g., ['*.mp3', '*.wav'])
            max_concurrent: Maximum concurrent processing (defaults to settings)
            
        Returns:
            List[ProcessingResult]: Results for all processed files
        """
        # Set defaults
        recordings_dir = recordings_directory or settings.RECORDINGS_DIR
        patterns = file_patterns or ['*.mp3', '*.wav', '*.m4a', '*.flac', '*.ogg']
        max_workers = max_concurrent or settings.MAX_CONCURRENT_PROCESSES
        
        # Find audio files
        audio_files = self._find_audio_files(recordings_dir, patterns)
        
        if not audio_files:
            logger.warning(f"No audio files found in {recordings_dir}")
            return []
        
        logger.info(f"Found {len(audio_files)} audio files for batch processing")
        
        # Process files concurrently
        if settings.ENABLE_PARALLEL_PROCESSING and len(audio_files) > 1:
            results = await self._process_batch_parallel(audio_files, max_workers)
        else:
            results = await self._process_batch_sequential(audio_files)
        
        # Generate batch summary
        self._log_batch_summary(results)
        
        return results
    
    async def process_by_filename(self, filename: str) -> ProcessingResult:
        """
        Process audio file by filename (looks in recordings directory)
        
        Args:
            filename: Name of the audio file in recordings directory
            
        Returns:
            ProcessingResult: Analysis results
        """
        file_path = os.path.join(settings.RECORDINGS_DIR, filename)
        
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Audio file not found: {file_path}")
        
        return await self.process_audio_file(file_path)
    
    async def _validate_audio_file(self, file_path: str) -> bool:
        """Validate audio file"""
        try:
            return validate_audio_file(file_path, self.config)
        except Exception as e:
            logger.error(f"Audio file validation failed: {str(e)}")
            return False
    
    def _get_audio_file_info(self, file_path: str) -> AudioFileInfo:
        """Get audio file information"""
        try:
            return self.stt_manager.services[list(self.stt_manager.services.keys())[0]]._get_audio_info(file_path)
        except Exception as e:
            logger.error(f"Failed to get audio info: {str(e)}")
            # Return basic info
            file_path_obj = Path(file_path)
            return AudioFileInfo(
                file_path=str(file_path_obj),
                file_name=file_path_obj.name,
                file_size=file_path_obj.stat().st_size,
                duration=get_audio_duration(file_path),
                format=file_path_obj.suffix.lower().replace('.', '')
            )
    
    async def _perform_stt(self, file_path: str, preferred_engine: Optional[STTEngine]) -> STTResult:
        """Perform speech-to-text conversion"""
        if not self.stt_manager:
            raise RuntimeError("STT manager not initialized")
        
        return await self.stt_manager.transcribe_audio(file_path, preferred_engine)
    
    async def _perform_analysis(self, stt_result: STTResult) -> Dict[str, Any]:
        """Perform call analysis"""
        if not self.analysis_service:
            raise RuntimeError("Analysis service not initialized")
        
        # Get matchmaking analysis
        matchmaking_analysis = await self.analysis_service.generate_comprehensive_matchmaking_analysis(stt_result)
        
        # Convert to expected format for ProcessingResult
        return {
            "summary": CallSummary(
                key_points=[matchmaking_analysis.concise_summary],
                customer_intent=matchmaking_analysis.customer_intent,
                agent_response=matchmaking_analysis.agent_response,
                outcome=matchmaking_analysis.outcome,
                next_steps=matchmaking_analysis.next_steps
            ),
            "disposition": CallDisposition(
                disposition_type=CallDispositionType.INTERESTED,  # Default for matchmaking
                confidence_score=0.8,     # Default confidence
                customer_satisfaction=4,  # Default rating
                agent_performance=4,      # Default rating
                call_quality=4,           # Default rating
                reasons=["Matchmaking inquiry", "Engaged customer", "Potential conversion"]
            ),
            "matchmaking_analysis": matchmaking_analysis,  # Include full matchmaking data
            "insights": matchmaking_analysis.model_dump()   # For saving/export
        }
    
    async def _save_results(self, result: ProcessingResult, insights: Dict[str, Any]):
        """Save processing results to outputs directory"""
        try:
            await save_processing_result(result, insights, self.config)
            logger.info(f"Results saved for {result.file_name}")
        except Exception as e:
            logger.error(f"Failed to save results: {str(e)}")
    
    def _find_audio_files(self, directory: str, patterns: List[str]) -> List[str]:
        """Find audio files matching patterns"""
        audio_files = []
        dir_path = Path(directory)
        
        if not dir_path.exists():
            logger.warning(f"Directory does not exist: {directory}")
            return []
        
        for pattern in patterns:
            files = list(dir_path.glob(pattern))
            audio_files.extend([str(f) for f in files])
        
        return sorted(list(set(audio_files)))  # Remove duplicates and sort
    
    async def _process_batch_parallel(self, audio_files: List[str], max_workers: int) -> List[ProcessingResult]:
        """Process files in parallel with concurrency limit"""
        semaphore = asyncio.Semaphore(max_workers)
        
        async def process_with_semaphore(file_path: str) -> ProcessingResult:
            async with semaphore:
                return await self.process_audio_file(file_path)
        
        tasks = [process_with_semaphore(file_path) for file_path in audio_files]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle exceptions
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Failed to process {audio_files[i]}: {str(result)}")
                # Create error result
                error_result = ProcessingResult(
                    file_name=Path(audio_files[i]).name,
                    file_path=audio_files[i],
                    processing_timestamp=datetime.now(),
                    stt_result=STTResult(
                        transcript="", confidence=0.0, language_detected="",
                        engine_used=STTEngine.DEEPGRAM, processing_time=0.0, word_count=0
                    ),
                    summary=CallSummary(
                        key_points=["Batch processing failed"],
                        customer_intent="Unknown", agent_response="Unknown", outcome="Error"
                    ),
                    disposition=CallDisposition(
                        disposition_type="information_request", confidence_score=0.0,
                        customer_satisfaction=1, agent_performance=1, call_quality=1,
                        reasons=["Batch processing error"]
                    ),
                    total_processing_time=0.0, audio_duration=0.0,
                    success=False, errors=[str(result)]
                )
                processed_results.append(error_result)
            else:
                processed_results.append(result)
        
        return processed_results
    
    async def _process_batch_sequential(self, audio_files: List[str]) -> List[ProcessingResult]:
        """Process files sequentially"""
        results = []
        
        for i, file_path in enumerate(audio_files):
            logger.info(f"Processing file {i+1}/{len(audio_files)}: {Path(file_path).name}")
            result = await self.process_audio_file(file_path)
            results.append(result)
        
        return results
    
    def _log_batch_summary(self, results: List[ProcessingResult]):
        """Log batch processing summary"""
        total_files = len(results)
        successful = sum(1 for r in results if r.success)
        failed = total_files - successful
        
        total_audio_duration = sum(r.audio_duration for r in results)
        total_processing_time = sum(r.total_processing_time for r in results)
        
        logger.info(f"""
        Batch Processing Summary:
        ========================
        Total files: {total_files}
        Successful: {successful}
        Failed: {failed}
        Total audio duration: {total_audio_duration:.2f} seconds
        Total processing time: {total_processing_time:.2f} seconds
        Average processing ratio: {total_processing_time/total_audio_duration:.2f}x real-time
        """)
    
    def get_supported_engines(self) -> List[STTEngine]:
        """Get list of available STT engines"""
        if not self.stt_manager:
            return []
        return self.stt_manager.get_available_engines()
    
    async def test_engine(self, engine: STTEngine, test_file: Optional[str] = None) -> Dict[str, Any]:
        """Test a specific STT engine"""
        if not self.stt_manager:
            raise RuntimeError("STT manager not initialized")
        
        # Use a test file or find one in recordings
        if not test_file:
            test_files = self._find_audio_files(settings.RECORDINGS_DIR, ['*.mp3', '*.wav'])
            if not test_files:
                raise FileNotFoundError("No test audio files found")
            test_file = test_files[0]
        
        try:
            start_time = time.time()
            result = await self.stt_manager.transcribe_audio(test_file, engine)
            test_time = time.time() - start_time
            
            return {
                "engine": engine.value,
                "success": True,
                "test_file": test_file,
                "transcript_length": len(result.transcript),
                "confidence": result.confidence,
                "processing_time": test_time,
                "word_count": result.word_count
            }
        except Exception as e:
            return {
                "engine": engine.value,
                "success": False,
                "error": str(e),
                "test_file": test_file
            }


# Factory function
def create_hindi_audio_processor(output_language='english', config: Optional[ProcessingConfig] = None) -> HindiAudioProcessor:
    """Factory function to create Hindi audio processor"""

    return HindiAudioProcessor(config, output_language)