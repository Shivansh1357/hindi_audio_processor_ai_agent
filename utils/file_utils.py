import os
import librosa
from pathlib import Path
from typing import List, Optional
import logging

from models.audio_models import ProcessingConfig
from config.settings import settings

logger = logging.getLogger(__name__)


def validate_audio_file(file_path: str, config: Optional[ProcessingConfig] = None) -> bool:
    """
    Validate audio file for processing
    
    Args:
        file_path: Path to the audio file
        config: Processing configuration
        
    Returns:
        bool: True if file is valid for processing
    """
    try:
        # Check if file exists
        if not os.path.exists(file_path):
            logger.error(f"File does not exist: {file_path}")
            return False
        
        # Check file size
        file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
        max_size = getattr(config, 'max_file_size_mb', settings.MAX_FILE_SIZE_MB)
        
        if file_size_mb > max_size:
            logger.error(f"File too large: {file_size_mb:.2f} MB > {max_size} MB")
            return False
        
        # Check file format
        file_extension = Path(file_path).suffix.lower().replace('.', '')
        supported_formats = getattr(config, 'supported_formats', ['mp3', 'wav', 'm4a', 'flac', 'ogg'])
        
        if file_extension not in [fmt.lower() for fmt in settings.SUPPORTED_FORMATS]:
            logger.error(f"Unsupported format: {file_extension}")
            return False
        
        # Try to load audio file to validate it
        try:
            y, sr = librosa.load(file_path, sr=None, duration=1.0)  # Load just 1 second for validation
            if len(y) == 0:
                logger.error("Audio file appears to be empty or corrupted")
                return False
        except Exception as e:
            logger.error(f"Cannot load audio file: {str(e)}")
            return False
        
        # Check duration
        duration = get_audio_duration(file_path)
        max_duration = getattr(config, 'max_audio_duration', settings.MAX_AUDIO_DURATION) if config else settings.MAX_AUDIO_DURATION
        
        if duration > max_duration:
            logger.error(f"Audio too long: {duration:.2f}s > {max_duration}s")
            return False
        
        if duration < 1.0:
            logger.error(f"Audio too short: {duration:.2f}s < 1.0s")
            return False
        
        logger.info(f"Audio file validation passed: {file_path}")
        return True
        
    except Exception as e:
        logger.error(f"Audio file validation failed: {str(e)}")
        return False


def get_audio_duration(file_path: str) -> float:
    """
    Get audio file duration in seconds
    
    Args:
        file_path: Path to the audio file
        
    Returns:
        float: Duration in seconds
    """
    try:
        y, sr = librosa.load(file_path, sr=None)
        duration = librosa.get_duration(y=y, sr=sr)
        return duration
    except Exception as e:
        logger.error(f"Failed to get audio duration: {str(e)}")
        return 0.0


def ensure_directory_exists(directory_path: str) -> bool:
    """
    Ensure directory exists, create if it doesn't
    
    Args:
        directory_path: Path to the directory
        
    Returns:
        bool: True if directory exists or was created successfully
    """
    try:
        Path(directory_path).mkdir(parents=True, exist_ok=True)
        return True
    except Exception as e:
        logger.error(f"Failed to create directory {directory_path}: {str(e)}")
        return False


def get_safe_filename(filename: str) -> str:
    """
    Get a safe filename by removing/replacing invalid characters
    
    Args:
        filename: Original filename
        
    Returns:
        str: Safe filename
    """
    # Replace invalid characters
    invalid_chars = '<>:"/\\|?*'
    safe_filename = filename
    
    for char in invalid_chars:
        safe_filename = safe_filename.replace(char, '_')
    
    # Remove multiple underscores
    while '__' in safe_filename:
        safe_filename = safe_filename.replace('__', '_')
    
    # Remove leading/trailing underscores and dots
    safe_filename = safe_filename.strip('_.')
    
    return safe_filename


def find_audio_files_in_directory(directory: str, recursive: bool = False) -> List[str]:
    """
    Find all audio files in a directory
    
    Args:
        directory: Directory to search
        recursive: Whether to search recursively
        
    Returns:
        List[str]: List of audio file paths
    """
    audio_files = []
    dir_path = Path(directory)
    
    if not dir_path.exists():
        logger.warning(f"Directory does not exist: {directory}")
        return []
    
    # Define search pattern
    search_func = dir_path.rglob if recursive else dir_path.glob
    
    # Search for each supported format
    for fmt in settings.SUPPORTED_FORMATS:
        pattern = f"*.{fmt}" if not recursive else f"**/*.{fmt}"
        files = list(search_func(pattern))
        audio_files.extend([str(f) for f in files])
    
    return sorted(list(set(audio_files)))  # Remove duplicates and sort


def convert_audio_format(input_path: str, output_path: str, target_format: str = 'wav', 
                        sample_rate: int = 16000) -> bool:
    """
    Convert audio file to different format
    
    Args:
        input_path: Input audio file path
        output_path: Output audio file path
        target_format: Target format (wav, mp3, etc.)
        sample_rate: Target sample rate
        
    Returns:
        bool: True if conversion successful
    """
    try:
        # Load audio
        y, sr = librosa.load(input_path, sr=sample_rate)
        
        # Save in target format
        if target_format.lower() == 'wav':
            import soundfile as sf
            sf.write(output_path, y, sr)
        else:
            # For other formats, you might need additional libraries like pydub
            logger.warning(f"Format {target_format} conversion not implemented, using WAV")
            import soundfile as sf
            output_path = output_path.replace(f'.{target_format}', '.wav')
            sf.write(output_path, y, sr)
        
        logger.info(f"Audio converted: {input_path} -> {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"Audio conversion failed: {str(e)}")
        return False


def get_file_info(file_path: str) -> dict:
    """
    Get comprehensive file information
    
    Args:
        file_path: Path to the file
        
    Returns:
        dict: File information
    """
    try:
        file_path_obj = Path(file_path)
        stat = file_path_obj.stat()
        
        # Get audio specific info
        duration = get_audio_duration(file_path)
        
        try:
            y, sr = librosa.load(file_path, sr=None)
            channels = 1 if len(y.shape) == 1 else y.shape[0]
            sample_rate = sr
        except:
            channels = None
            sample_rate = None
        
        return {
            'name': file_path_obj.name,
            'path': str(file_path_obj),
            'size_bytes': stat.st_size,
            'size_mb': stat.st_size / (1024 * 1024),
            'created': stat.st_ctime,
            'modified': stat.st_mtime,
            'extension': file_path_obj.suffix.lower(),
            'duration_seconds': duration,
            'sample_rate': sample_rate,
            'channels': channels,
            'is_valid': validate_audio_file(file_path)
        }
    except Exception as e:
        logger.error(f"Failed to get file info: {str(e)}")
        return {'error': str(e)}


def cleanup_temp_files(directory: str, pattern: str = "*_converted.*"):
    """
    Clean up temporary files
    
    Args:
        directory: Directory to clean
        pattern: File pattern to match
    """
    try:
        dir_path = Path(directory)
        if dir_path.exists():
            temp_files = list(dir_path.glob(pattern))
            for temp_file in temp_files:
                try:
                    temp_file.unlink()
                    logger.info(f"Cleaned up temp file: {temp_file}")
                except Exception as e:
                    logger.error(f"Failed to delete temp file {temp_file}: {str(e)}")
    except Exception as e:
        logger.error(f"Cleanup failed: {str(e)}")


def split_audio_file(file_path: str, chunk_duration: int = 30) -> List[str]:
    """
    Split audio file into chunks
    
    Args:
        file_path: Path to the audio file
        chunk_duration: Duration of each chunk in seconds
        
    Returns:
        List[str]: List of chunk file paths
    """
    try:
        y, sr = librosa.load(file_path, sr=None)
        total_duration = librosa.get_duration(y=y, sr=sr)
        
        if total_duration <= chunk_duration:
            return [file_path]  # No need to split
        
        chunk_files = []
        file_path_obj = Path(file_path)
        base_name = file_path_obj.stem
        extension = file_path_obj.suffix
        directory = file_path_obj.parent
        
        chunk_samples = chunk_duration * sr
        num_chunks = int(total_duration / chunk_duration) + 1
        
        for i in range(num_chunks):
            start_sample = i * chunk_samples
            end_sample = min((i + 1) * chunk_samples, len(y))
            
            if start_sample >= len(y):
                break
            
            chunk_audio = y[start_sample:end_sample]
            chunk_filename = f"{base_name}_chunk_{i+1:03d}{extension}"
            chunk_path = directory / chunk_filename
            
            # Save chunk
            import soundfile as sf
            sf.write(str(chunk_path), chunk_audio, sr)
            chunk_files.append(str(chunk_path))
        
        logger.info(f"Split audio into {len(chunk_files)} chunks")
        return chunk_files
        
    except Exception as e:
        logger.error(f"Audio splitting failed: {str(e)}")
        return [file_path]  # Return original file if splitting fails