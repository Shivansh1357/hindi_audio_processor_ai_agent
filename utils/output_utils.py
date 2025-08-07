import os
import json
import csv
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional
import logging

from models.audio_models import ProcessingResult, ProcessingConfig
from config.settings import settings
from utils.file_utils import ensure_directory_exists, get_safe_filename

logger = logging.getLogger(__name__)


async def save_processing_result(
    result: ProcessingResult,
    insights: Dict[str, Any],
    config: Optional[ProcessingConfig] = None
) -> Dict[str, str]:
    """
    Save processing result in multiple formats
    
    Args:
        result: ProcessingResult object
        insights: Additional insights dictionary
        config: Processing configuration
        
    Returns:
        Dict[str, str]: Dictionary of saved file paths
    """
    output_dir = settings.OUTPUTS_DIR
    ensure_directory_exists(output_dir)
    
    # Create subdirectory with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_filename = get_safe_filename(Path(result.file_name).stem)
    result_dir = os.path.join(output_dir, f"{safe_filename}_{timestamp}")
    ensure_directory_exists(result_dir)
    
    saved_files = {}
    
    try:
        # Save JSON format (always)
        json_path = await save_json_result(result, insights, result_dir)
        saved_files['json'] = json_path
        
        # Save transcript separately
        transcript_path = await save_transcript(result, result_dir)
        saved_files['transcript'] = transcript_path
        
        # Save summary
        summary_path = await save_summary(result, result_dir)
        saved_files['summary'] = summary_path
        
        # Save additional formats based on configuration
        output_format = config.output_format if config else settings.OUTPUT_FORMAT
        
        if output_format == 'csv' or settings.OUTPUT_FORMAT == 'csv':
            csv_path = await save_csv_result(result, result_dir)
            saved_files['csv'] = csv_path
        
        if output_format == 'xml' or settings.OUTPUT_FORMAT == 'xml':
            xml_path = await save_xml_result(result, result_dir)
            saved_files['xml'] = xml_path
        
        # Save detailed insights
        insights_path = await save_insights(insights, result_dir)
        saved_files['insights'] = insights_path
        
        logger.info(f"Results saved to: {result_dir}")
        return saved_files
        
    except Exception as e:
        logger.error(f"Failed to save results: {str(e)}")
        return {}


async def save_json_result(result: ProcessingResult, insights: Dict[str, Any], output_dir: str) -> str:
    """Save result as JSON"""
    try:
        # Combine result and insights
        full_result = {
            "processing_info": {
                "file_name": result.file_name,
                "file_path": result.file_path,
                "processing_timestamp": result.processing_timestamp.isoformat(),
                "total_processing_time": result.total_processing_time,
                "audio_duration": result.audio_duration,
                "success": result.success,
                "errors": result.errors
            },
            "stt_result": {
                "transcript": result.stt_result.transcript,
                "confidence": result.stt_result.confidence,
                "language_detected": result.stt_result.language_detected,
                "engine_used": result.stt_result.engine_used.value,
                "processing_time": result.stt_result.processing_time,
                "word_count": result.stt_result.word_count,
                "metadata": str(result.stt_result.metadata) if result.stt_result.metadata else {}
            },
            "analysis_results": {
                "summary": {
                    "key_points": result.summary.key_points,
                    "customer_intent": result.summary.customer_intent,
                    "agent_response": result.summary.agent_response,
                    "outcome": result.summary.outcome,
                    "next_steps": result.summary.next_steps
                },
                "disposition": {
                    "disposition_type": result.disposition.disposition_type.value,
                    "confidence_score": result.disposition.confidence_score,
                    "customer_satisfaction": result.disposition.customer_satisfaction,
                    "agent_performance": result.disposition.agent_performance,
                    "call_quality": result.disposition.call_quality,
                    "reasons": result.disposition.reasons,
                    "sentiment_analysis": result.disposition.sentiment_analysis
                }
            },
            "insights": insights
        }
        
        json_path = os.path.join(output_dir, "complete_analysis.json")
        
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(full_result, f, ensure_ascii=False, indent=2)
        
        logger.info(f"JSON result saved: {json_path}")
        return json_path
        
    except Exception as e:
        logger.error(f"Failed to save JSON result: {str(e)}")
        raise


async def save_transcript(result: ProcessingResult, output_dir: str) -> str:
    """Save transcript as text file"""
    try:
        transcript_path = os.path.join(output_dir, "transcript.txt")
        
        with open(transcript_path, 'w', encoding='utf-8') as f:
            f.write(f"Transcript for: {result.file_name}\n")
            f.write(f"Processed on: {result.processing_timestamp.isoformat()}\n")
            f.write(f"STT Engine: {result.stt_result.engine_used.value}\n")
            f.write(f"Confidence: {result.stt_result.confidence:.2f}\n")
            f.write(f"Word Count: {result.stt_result.word_count}\n")
            f.write(f"Processing Time: {result.stt_result.processing_time:.2f} seconds\n")
            f.write("=" * 50 + "\n\n")
            f.write(result.stt_result.transcript)
        
        logger.info(f"Transcript saved: {transcript_path}")
        return transcript_path
        
    except Exception as e:
        logger.error(f"Failed to save transcript: {str(e)}")
        raise


async def save_summary(result: ProcessingResult, output_dir: str) -> str:
    """Save call summary as text file"""
    try:
        summary_path = os.path.join(output_dir, "call_summary.txt")
        
        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write(f"Call Summary for: {result.file_name}\n")
            f.write("=" * 50 + "\n\n")
            
            f.write("मुख्य बिंदु (Key Points):\n")
            for i, point in enumerate(result.summary.key_points, 1):
                f.write(f"{i}. {point}\n")
            
            f.write(f"\nग्राहक का उद्देश्य (Customer Intent): {result.summary.customer_intent}\n")
            f.write(f"एजेंट की प्रतिक्रिया (Agent Response): {result.summary.agent_response}\n")
            f.write(f"परिणाम (Outcome): {result.summary.outcome}\n")
            
            if result.summary.next_steps:
                f.write(f"अगले कदम (Next Steps): {result.summary.next_steps}\n")
            
            f.write("\n" + "=" * 50 + "\n")
            f.write("Call Disposition Analysis:\n")
            f.write(f"Disposition: {result.disposition.disposition_type.value}\n")
            f.write(f"Confidence: {result.disposition.confidence_score:.2f}\n")
            f.write(f"Customer Satisfaction: {result.disposition.customer_satisfaction}/5\n")
            f.write(f"Agent Performance: {result.disposition.agent_performance}/5\n")
            f.write(f"Call Quality: {result.disposition.call_quality}/5\n")
            
            f.write("\nReasons:\n")
            for reason in result.disposition.reasons:
                f.write(f"- {reason}\n")
        
        logger.info(f"Summary saved: {summary_path}")
        return summary_path
        
    except Exception as e:
        logger.error(f"Failed to save summary: {str(e)}")
        raise


async def save_csv_result(result: ProcessingResult, output_dir: str) -> str:
    """Save result as CSV"""
    try:
        csv_path = os.path.join(output_dir, "analysis_data.csv")
        
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # Header
            writer.writerow([
                'File Name', 'Processing Time', 'Audio Duration', 'Success',
                'STT Engine', 'STT Confidence', 'Word Count',
                'Customer Intent', 'Outcome', 'Next Steps',
                'Disposition Type', 'Disposition Confidence',
                'Customer Satisfaction', 'Agent Performance', 'Call Quality'
            ])
            
            # Data
            writer.writerow([
                result.file_name,
                result.total_processing_time,
                result.audio_duration,
                result.success,
                result.stt_result.engine_used.value,
                result.stt_result.confidence,
                result.stt_result.word_count,
                result.summary.customer_intent,
                result.summary.outcome,
                result.summary.next_steps or '',
                result.disposition.disposition_type.value,
                result.disposition.confidence_score,
                result.disposition.customer_satisfaction,
                result.disposition.agent_performance,
                result.disposition.call_quality
            ])
            
            # Key points
            writer.writerow([])
            writer.writerow(['Key Points:'])
            for i, point in enumerate(result.summary.key_points, 1):
                writer.writerow([f'Point {i}', point])
            
            # Disposition reasons
            writer.writerow([])
            writer.writerow(['Disposition Reasons:'])
            for i, reason in enumerate(result.disposition.reasons, 1):
                writer.writerow([f'Reason {i}', reason])
        
        logger.info(f"CSV result saved: {csv_path}")
        return csv_path
        
    except Exception as e:
        logger.error(f"Failed to save CSV result: {str(e)}")
        raise


async def save_xml_result(result: ProcessingResult, output_dir: str) -> str:
    """Save result as XML"""
    try:
        # Create XML structure
        root = ET.Element("CallAnalysis")
        root.set("file", result.file_name)
        root.set("timestamp", result.processing_timestamp.isoformat())
        
        # Processing info
        processing = ET.SubElement(root, "ProcessingInfo")
        ET.SubElement(processing, "TotalTime").text = str(result.total_processing_time)
        ET.SubElement(processing, "AudioDuration").text = str(result.audio_duration)
        ET.SubElement(processing, "Success").text = str(result.success)
        
        # STT result
        stt = ET.SubElement(root, "STTResult")
        ET.SubElement(stt, "Engine").text = result.stt_result.engine_used.value
        ET.SubElement(stt, "Confidence").text = str(result.stt_result.confidence)
        ET.SubElement(stt, "WordCount").text = str(result.stt_result.word_count)
        ET.SubElement(stt, "ProcessingTime").text = str(result.stt_result.processing_time)
        transcript_elem = ET.SubElement(stt, "Transcript")
        transcript_elem.text = result.stt_result.transcript
        
        # Summary
        summary = ET.SubElement(root, "Summary")
        ET.SubElement(summary, "CustomerIntent").text = result.summary.customer_intent
        ET.SubElement(summary, "AgentResponse").text = result.summary.agent_response
        ET.SubElement(summary, "Outcome").text = result.summary.outcome
        if result.summary.next_steps:
            ET.SubElement(summary, "NextSteps").text = result.summary.next_steps
        
        key_points = ET.SubElement(summary, "KeyPoints")
        for i, point in enumerate(result.summary.key_points, 1):
            point_elem = ET.SubElement(key_points, "Point")
            point_elem.set("number", str(i))
            point_elem.text = point
        
        # Disposition
        disposition = ET.SubElement(root, "Disposition")
        ET.SubElement(disposition, "Type").text = result.disposition.disposition_type.value
        ET.SubElement(disposition, "Confidence").text = str(result.disposition.confidence_score)
        ET.SubElement(disposition, "CustomerSatisfaction").text = str(result.disposition.customer_satisfaction)
        ET.SubElement(disposition, "AgentPerformance").text = str(result.disposition.agent_performance)
        ET.SubElement(disposition, "CallQuality").text = str(result.disposition.call_quality)
        
        reasons = ET.SubElement(disposition, "Reasons")
        for i, reason in enumerate(result.disposition.reasons, 1):
            reason_elem = ET.SubElement(reasons, "Reason")
            reason_elem.set("number", str(i))
            reason_elem.text = reason
        
        # Save XML
        xml_path = os.path.join(output_dir, "analysis_result.xml")
        tree = ET.ElementTree(root)
        tree.write(xml_path, encoding='utf-8', xml_declaration=True)
        
        logger.info(f"XML result saved: {xml_path}")
        return xml_path
        
    except Exception as e:
        logger.error(f"Failed to save XML result: {str(e)}")
        raise


async def save_insights(insights: Dict[str, Any], output_dir: str) -> str:
    """Save detailed insights as JSON"""
    try:
        insights_path = os.path.join(output_dir, "detailed_insights.json")
        
        with open(insights_path, 'w', encoding='utf-8') as f:
            json.dump(insights, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Insights saved: {insights_path}")
        return insights_path
        
    except Exception as e:
        logger.error(f"Failed to save insights: {str(e)}")
        raise


def create_batch_report(results: list, output_dir: str) -> str:
    """Create batch processing report"""
    try:
        ensure_directory_exists(output_dir)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = os.path.join(output_dir, f"batch_report_{timestamp}.json")
        
        # Calculate statistics
        total_files = len(results)
        successful = sum(1 for r in results if r.success)
        failed = total_files - successful
        
        total_audio_duration = sum(r.audio_duration for r in results)
        total_processing_time = sum(r.total_processing_time for r in results)
        avg_confidence = sum(r.stt_result.confidence for r in results if r.success) / successful if successful > 0 else 0
        
        # Create report
        report = {
            "batch_info": {
                "timestamp": timestamp,
                "total_files": total_files,
                "successful": successful,
                "failed": failed,
                "success_rate": (successful / total_files) * 100 if total_files > 0 else 0
            },
            "performance_metrics": {
                "total_audio_duration": total_audio_duration,
                "total_processing_time": total_processing_time,
                "processing_ratio": total_processing_time / total_audio_duration if total_audio_duration > 0 else 0,
                "average_confidence": avg_confidence
            },
            "file_results": []
        }
        
        # Add individual file results
        for result in results:
            file_result = {
                "file_name": result.file_name,
                "success": result.success,
                "audio_duration": result.audio_duration,
                "processing_time": result.total_processing_time,
                "stt_confidence": result.stt_result.confidence if result.success else 0,
                "disposition": result.disposition.disposition_type.value if result.success else "failed",
                "customer_satisfaction": result.disposition.customer_satisfaction if result.success else 0,
                "errors": result.errors
            }
            report["file_results"].append(file_result)
        
        # Save report
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Batch report saved: {report_path}")
        return report_path
        
    except Exception as e:
        logger.error(f"Failed to create batch report: {str(e)}")
        raise