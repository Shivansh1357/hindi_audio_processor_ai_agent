# Hindi Audio Processor - Usage Examples

## Quick Start

### 1. Setup Environment

```bash
# Copy environment configuration
cp hindi_audio_processor/env_example.txt .env

# Edit .env file with your API keys
# At minimum, set:
# - DEEPGRAM_API_KEY (for STT)
# - AWS credentials (for analysis)
```

### 2. Install Dependencies

```bash
pip install -r hindi_audio_processor/requirements.txt
```

### 3. Add Audio Files

```bash
# Copy your Hindi audio recordings to:
cp your_audio_files.mp3 hindi_audio_processor/recordings/
```

## Command Line Usage

### Process Single File

```bash
# Basic processing
python hindi_audio_processor/main.py process-file hindi_audio_processor/recordings/call_001.mp3

# With specific STT engine
python hindi_audio_processor/main.py process-file recordings/call_001.mp3 --engine deepgram
```

### Batch Processing

```bash
# Process all files in recordings directory
python hindi_audio_processor/main.py process-batch

# Custom directory and concurrency
python hindi_audio_processor/main.py process-batch --directory /path/to/audio --max-concurrent 5
```

### Test STT Engines

```bash
# Test all available engines
python hindi_audio_processor/main.py test-engines

# Test with specific file
python hindi_audio_processor/main.py test-engines --test-file recordings/sample.mp3
```

### List Available Recordings

```bash
python hindi_audio_processor/main.py list-recordings
```

## Python API Usage

### Basic Processing

```python
import asyncio
from hindi_audio_processor.services.processor import create_hindi_audio_processor

async def process_audio():
    processor = create_hindi_audio_processor()
    
    # Process single file
    result = await processor.process_audio_file("recordings/call_001.mp3")
    
    if result.success:
        print("5-Point Summary:")
        for i, point in enumerate(result.summary.key_points, 1):
            print(f"{i}. {point}")
        
        print(f"\nDisposition: {result.disposition.disposition_type.value}")
        print(f"Customer Satisfaction: {result.disposition.customer_satisfaction}/5")

# Run
asyncio.run(process_audio())
```

### Batch Processing

```python
import asyncio
from hindi_audio_processor.services.processor import create_hindi_audio_processor

async def batch_process():
    processor = create_hindi_audio_processor()
    
    # Process all files in recordings directory
    results = await processor.process_batch(
        recordings_directory="hindi_audio_processor/recordings",
        max_concurrent=3
    )
    
    # Analyze results
    successful = [r for r in results if r.success]
    print(f"Processed {len(successful)}/{len(results)} files successfully")
    
    # Disposition summary
    dispositions = {}
    for result in successful:
        dtype = result.disposition.disposition_type.value
        dispositions[dtype] = dispositions.get(dtype, 0) + 1
    
    print("Disposition Summary:")
    for dtype, count in dispositions.items():
        print(f"  {dtype}: {count}")

asyncio.run(batch_process())
```

### Custom Configuration

```python
from hindi_audio_processor.models.audio_models import ProcessingConfig, STTEngine
from hindi_audio_processor.services.processor import create_hindi_audio_processor

# Custom configuration
config = ProcessingConfig(
    preferred_stt_engine=STTEngine.GOOGLE,
    fallback_engines=[STTEngine.DEEPGRAM, STTEngine.AZURE],
    summary_language="hindi",
    max_audio_duration=1800,  # 30 minutes
    save_transcripts=True,
    output_format="json"
)

processor = create_hindi_audio_processor(config)
```

### Process by Filename

```python
import asyncio
from hindi_audio_processor.services.processor import create_hindi_audio_processor

async def process_by_name():
    processor = create_hindi_audio_processor()
    
    # Process file by name (looks in recordings directory)
    result = await processor.process_by_filename("call_001.mp3")
    
    print(f"Customer Intent: {result.summary.customer_intent}")
    print(f"Call Outcome: {result.summary.outcome}")
    print(f"Next Steps: {result.summary.next_steps}")

asyncio.run(process_by_name())
```

## Output Structure

### JSON Output Example

```json
{
  "processing_info": {
    "file_name": "call_001.mp3",
    "processing_timestamp": "2024-01-15T10:30:00+05:30",
    "total_processing_time": 45.2,
    "audio_duration": 180.5,
    "success": true
  },
  "stt_result": {
    "transcript": "नमस्ते, मैं राज कुमार बोल रहा हूं...",
    "confidence": 0.92,
    "engine_used": "deepgram",
    "word_count": 156
  },
  "analysis_results": {
    "summary": {
      "key_points": [
        "ग्राहक ने लोन की जानकारी मांगी",
        "एजेंट ने ब्याज दरों की व्याख्या की",
        "ग्राहक ने आवेदन प्रक्रिया पूछी",
        "एजेंट ने आवश्यक दस्तावेज बताए",
        "अगले हफ्ते मीटिंग तय की गई"
      ],
      "customer_intent": "होम लोन के लिए जानकारी प्राप्त करना",
      "agent_response": "विस्तृत जानकारी और सहायता प्रदान की",
      "outcome": "सफल परामर्श, फॉलो-अप मीटिंग निर्धारित",
      "next_steps": "अगले हफ्ते दस्तावेज वेरिफिकेशन मीटिंग"
    },
    "disposition": {
      "disposition_type": "qualified_lead",
      "confidence_score": 0.88,
      "customer_satisfaction": 4,
      "agent_performance": 4,
      "call_quality": 4,
      "reasons": [
        "ग्राहक ने सक्रिय रुचि दिखाई",
        "सभी प्रश्नों के संतोषजनक उत्तर मिले"
      ]
    }
  }
}
```

## Integration with Current Project

### Using with Existing MongoDB

```python
# Add to your existing service
from hindi_audio_processor.services.processor import create_hindi_audio_processor

class ExistingCallService:
    def __init__(self):
        self.hindi_processor = create_hindi_audio_processor()
    
    async def process_hindi_recording(self, recording_url: str, call_uuid: str):
        # Download recording
        audio_file = await self.download_recording(recording_url)
        
        # Process with Hindi processor
        result = await self.hindi_processor.process_audio_file(audio_file)
        
        # Store results in your existing MongoDB
        await self.store_analysis_results(call_uuid, result)
```

### Queue Integration

```python
# Add to your quota scheduler
async def process_hindi_audio_queue():
    processor = create_hindi_audio_processor()
    
    # Get files from queue
    files_to_process = await get_pending_hindi_audio_files()
    
    # Process in batches
    for batch in chunks(files_to_process, 5):
        results = await processor.process_batch(batch)
        await update_processing_status(results)
```

## Troubleshooting

### Common Issues

1. **No STT engines available**
   - Check API keys in .env file
   - Verify network connectivity
   - Test individual engines

2. **Empty transcripts**
   - Check audio file quality
   - Verify audio is in Hindi
   - Try different STT engines

3. **Analysis errors**
   - Check AWS Bedrock configuration
   - Verify network connectivity
   - Check audio transcript quality

### Debug Mode

```python
import logging
logging.basicConfig(level=logging.DEBUG)

# This will show detailed processing logs
```

### Testing Setup

```bash
# Test configuration
python hindi_audio_processor/main.py test-engines

# Test with sample file
echo "नमस्ते" | festival --tts --language hindi > sample.wav
python hindi_audio_processor/main.py process-file sample.wav
```