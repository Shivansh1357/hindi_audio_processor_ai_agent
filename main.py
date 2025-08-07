#!/usr/bin/env python3
"""
Hindi Audio Call Processor - Main Entry Point

This script provides a command-line interface for processing Hindi audio call recordings.
It converts audio to text using multiple STT engines and generates analysis including
5-point summaries and call disposition ratings.

Usage:
    python main.py process-file <audio_file>
    python main.py process-batch [--directory <path>] [--max-concurrent <n>]
    python main.py test-engines [--test-file <path>]
    python main.py list-recordings
"""

import asyncio
import argparse
import sys
import os
import logging
from pathlib import Path
from typing import Optional, List

# Add project root to path
sys.path.append(str(Path(__file__).parent.parent))

from services.processor import create_hindi_audio_processor
from models.audio_models import STTEngine, ProcessingConfig
from config.settings import settings, validate_settings
from utils.file_utils import find_audio_files_in_directory
from utils.output_utils import create_batch_report

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(settings.LOG_FILE, encoding='utf-8')
    ]
)

logger = logging.getLogger(__name__)


async def process_single_file(file_path: str, engine: Optional[STTEngine] = None, output_lang: str = 'english') -> bool:
    """Process a single audio file"""
    try:

        processor = create_hindi_audio_processor(output_lang)
        
        print(f"🎵 Processing audio file: {file_path}")
        print(f"📁 Output directory: {settings.OUTPUTS_DIR}")
        
        result = await processor.process_audio_file(file_path, preferred_stt_engine=engine)
        
        if result.success:
            print("\n✅ Processing completed successfully!")
            print(f"⏱️  Total time: {result.total_processing_time:.2f} seconds")
            print(f"🎙️  Audio duration: {result.audio_duration:.2f} seconds")
            print(f"🔊 STT Engine: {result.stt_result.engine_used.value}")
            print(f"📝 Transcript length: {len(result.stt_result.transcript)} characters")
            print(f"🎯 Confidence: {result.stt_result.confidence:.2f}")
            print(f"🌐 Output Language: {output_lang}")
            
            print("\n📋 5-Point Summary:")
            for i, point in enumerate(result.summary.key_points, 1):
                print(f"  {i}. {point}")
            
            print(f"\n📊 Call Disposition: {result.disposition.disposition_type.value}")
            print(f"😊 Customer Satisfaction: {result.disposition.customer_satisfaction}/5")
            print(f"👨‍💼 Agent Performance: {result.disposition.agent_performance}/5")
            print(f"📞 Call Quality: {result.disposition.call_quality}/5")
            
            return True
        else:
            print("\n❌ Processing failed!")
            for error in result.errors:
                print(f"   Error: {error}")
            return False
            
    except Exception as e:
        print(f"\n❌ Processing failed with error: {str(e)}")
        logger.error(f"Processing failed: {str(e)}")
        return False


async def process_batch_files(
    directory: Optional[str] = None, 
    max_concurrent: Optional[int] = None,
    file_patterns: Optional[List[str]] = None
) -> bool:
    """Process multiple audio files in batch"""
    try:
        processor = create_hindi_audio_processor()
        
        recordings_dir = directory or settings.RECORDINGS_DIR
        patterns = file_patterns or ['*.mp3', '*.wav', '*.m4a', '*.flac', '*.ogg']
        
        print(f"🎵 Processing audio files from: {recordings_dir}")
        print(f"📁 Output directory: {settings.OUTPUTS_DIR}")
        print(f"🔧 Max concurrent: {max_concurrent or settings.MAX_CONCURRENT_PROCESSES}")
        
        # Find files
        audio_files = find_audio_files_in_directory(recordings_dir)
        if not audio_files:
            print(f"❌ No audio files found in {recordings_dir}")
            return False
        
        print(f"📂 Found {len(audio_files)} audio files")
        
        # Process batch
        results = await processor.process_batch(
            recordings_directory=recordings_dir,
            file_patterns=patterns,
            max_concurrent=max_concurrent
        )
        
        # Show results
        successful = sum(1 for r in results if r.success)
        failed = len(results) - successful
        
        print(f"\n✅ Batch processing completed!")
        print(f"📊 Results: {successful} successful, {failed} failed")
        
        if successful > 0:
            avg_confidence = sum(r.stt_result.confidence for r in results if r.success) / successful
            print(f"🎯 Average confidence: {avg_confidence:.2f}")
            
            # Show disposition summary
            dispositions = {}
            for r in results:
                if r.success:
                    dtype = r.disposition.disposition_type.value
                    dispositions[dtype] = dispositions.get(dtype, 0) + 1
            
            print("\n📊 Disposition Summary:")
            for dtype, count in dispositions.items():
                print(f"   {dtype}: {count}")
        
        # Create batch report
        report_path = create_batch_report(results, settings.OUTPUTS_DIR)
        print(f"📄 Batch report saved: {report_path}")
        
        return successful > 0
        
    except Exception as e:
        print(f"\n❌ Batch processing failed: {str(e)}")
        logger.error(f"Batch processing failed: {str(e)}")
        return False


async def test_stt_engines(test_file: Optional[str] = None) -> bool:
    """Test available STT engines"""
    try:
        processor = create_hindi_audio_processor()
        available_engines = processor.get_supported_engines()
        
        print(f"🔧 Testing {len(available_engines)} available STT engines")
        
        if not available_engines:
            print("❌ No STT engines are available!")
            return False
        
        # Find test file if not provided
        if not test_file:
            audio_files = find_audio_files_in_directory(settings.RECORDINGS_DIR)
            if not audio_files:
                print("❌ No test audio files found!")
                return False
            test_file = audio_files[0]
        
        print(f"📁 Test file: {test_file}")
        print()
        
        # Test each engine
        for engine in available_engines:
            print(f"🔧 Testing {engine.value}...")
            test_result = await processor.test_engine(engine, test_file)
            
            if test_result['success']:
                print(f"   ✅ Success!")
                print(f"   📝 Transcript length: {test_result['transcript_length']} chars")
                print(f"   🎯 Confidence: {test_result['confidence']:.2f}")
                print(f"   ⏱️  Time: {test_result['processing_time']:.2f}s")
                print(f"   📊 Words: {test_result['word_count']}")
            else:
                print(f"   ❌ Failed: {test_result['error']}")
            print()
        
        return True
        
    except Exception as e:
        print(f"\n❌ Engine testing failed: {str(e)}")
        logger.error(f"Engine testing failed: {str(e)}")
        return False


def list_recordings() -> bool:
    """List available audio recordings"""
    try:
        audio_files = find_audio_files_in_directory(settings.RECORDINGS_DIR)
        
        if not audio_files:
            print(f"📂 No audio files found in {settings.RECORDINGS_DIR}")
            return False
        
        print(f"📂 Audio files in {settings.RECORDINGS_DIR}:")
        print()
        
        for i, file_path in enumerate(audio_files, 1):
            file_name = Path(file_path).name
            file_size = Path(file_path).stat().st_size / (1024 * 1024)  # MB
            print(f"   {i:2d}. {file_name} ({file_size:.1f} MB)")
        
        print(f"\nTotal: {len(audio_files)} files")
        return True
        
    except Exception as e:
        print(f"❌ Failed to list recordings: {str(e)}")
        logger.error(f"Failed to list recordings: {str(e)}")
        return False


def setup_environment() -> bool:
    """Setup and validate environment"""
    try:
        print("🔧 Validating configuration...")
        
        # Validate settings
        errors = validate_settings()
        if errors:
            print("❌ Configuration errors found:")
            for error in errors:
                print(f"   - {error}")
            return False
        
        # Create directories
        os.makedirs(settings.RECORDINGS_DIR, exist_ok=True)
        os.makedirs(settings.OUTPUTS_DIR, exist_ok=True)
        os.makedirs(os.path.dirname(settings.LOG_FILE), exist_ok=True)
        
        print("✅ Configuration validated successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Environment setup failed: {str(e)}")
        return False


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Hindi Audio Call Processor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py process-file recordings/call_001.mp3
  python main.py process-file recordings/call_001.mp3 --engine deepgram
  python main.py process-batch --directory recordings --max-concurrent 3
  python main.py test-engines --test-file recordings/sample.mp3
  python main.py list-recordings
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Process single file
    process_file_parser = subparsers.add_parser('process-file', help='Process a single audio file')
    process_file_parser.add_argument('file_path', help='Path to the audio file')
    process_file_parser.add_argument(
        '--engine', 
        choices=[e.value for e in STTEngine], 
        help='Preferred STT engine'
    )
    process_file_parser.add_argument(
        '--output-lang',
        choices=['english', 'hindi'],
        default='english',
        help='Output language for analysis (english/hindi)'
    )
    
    # Process batch
    process_batch_parser = subparsers.add_parser('process-batch', help='Process multiple audio files')
    process_batch_parser.add_argument(
        '--directory', 
        default=settings.RECORDINGS_DIR, 
        help='Directory containing audio files'
    )
    process_batch_parser.add_argument(
        '--max-concurrent', 
        type=int, 
        default=settings.MAX_CONCURRENT_PROCESSES,
        help='Maximum concurrent processes'
    )
    process_batch_parser.add_argument(
        '--output-lang',
        choices=['english', 'hindi'],
        default='english',
        help='Output language for analysis (english/hindi)'
    )
    
    # Test engines
    test_engines_parser = subparsers.add_parser('test-engines', help='Test available STT engines')
    test_engines_parser.add_argument('--test-file', help='Audio file to use for testing')
    
    # List recordings
    subparsers.add_parser('list-recordings', help='List available audio recordings')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Setup environment
    if not setup_environment():
        sys.exit(1)
    
    # Execute commands
    try:
        if args.command == 'process-file':
            engine = STTEngine(args.engine) if args.engine else None
            output_lang = getattr(args, 'output_lang', 'english')

            success = asyncio.run(process_single_file(args.file_path, engine, output_lang))
        
        elif args.command == 'process-batch':
            output_lang = getattr(args, 'output_lang', 'english')
            success = asyncio.run(process_batch_files(args.directory, args.max_concurrent, output_lang))
        
        elif args.command == 'test-engines':
            success = asyncio.run(test_stt_engines(args.test_file))
        
        elif args.command == 'list-recordings':
            success = list_recordings()
        
        else:
            parser.print_help()
            return
        
        sys.exit(0 if success else 1)
        
    except KeyboardInterrupt:
        print("\n⚠️  Process interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ Unexpected error: {str(e)}")
        logger.error(f"Unexpected error: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()