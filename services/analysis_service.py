import asyncio
import json
import time
import re
from typing import Dict, Any, List, Optional
from datetime import datetime
import pytz

from langchain_aws import ChatBedrockConverse
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from hindi_audio_processor.models.audio_models import (
    STTResult, CallSummary, CallDisposition, CallDispositionType
)
from hindi_audio_processor.config.settings import settings

import logging
logger = logging.getLogger(__name__)


class HindiCallAnalysisService:
    """Service for analyzing Hindi call transcripts using LangChain and AWS Bedrock Claude"""
    
    def __init__(self, output_language='english'):
        # Initialize AWS Bedrock Claude
        self.llm = ChatBedrockConverse(
            model=settings.BEDROCK_MODEL,
            region_name=settings.AWS_REGION,
            aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
            temperature=0.1,
            max_tokens=4000,
        )
        self.output_language = output_language.lower()

    
    @staticmethod
    def _escape_braces(text: str) -> str:
        """Turn every { or } into a literal {{ or }} so LangChain ignores them."""
        return text.replace("{", "{{").replace("}", "}}")
    
    async def generate_call_summary(self, stt_result: STTResult) -> CallSummary:
        """Generate 5-point call summary from Hindi transcript"""
        logger.info(f"Generating call summary from Hindi transcript in {self.output_language}")
        logger.debug(f"Using {'English' if self.output_language == 'english' else 'Hindi'} prompt template")
        
        if self.output_language == 'english':
            summary_prompt = """
You are a call analysis expert. You have been given a Hindi call transcript. 
Please create a 5-point summary of this call.

Instructions:
1. Carefully read and understand the transcript
2. Identify the main 5 points of the call
3. Understand the customer's main purpose
4. Assess the agent's response and handling
5. Identify the final outcome of the call
6. If any follow-up is required, mention it

Respond in JSON format:
{{
    "key_points": [
        "First main point",
        "Second main point", 
        "Third main point",
        "Fourth main point",
        "Fifth main point"
    ],
    "customer_intent": "Customer's main purpose",
    "agent_response": "Agent's response summary",
    "outcome": "Final outcome of the call",
    "next_steps": "Next steps (if any)"
}}

Transcript:
{transcript}
        """
        else:
            summary_prompt = """ 
आप एक कॉल एनालिसिस एक्सपर्ट हैं। आपको एक हिंदी कॉल का ट्रांसक्रिप्ट दिया गया है। 
कृपया इस कॉल का 5-पॉइंट सारांश तैयार करें।

निर्देश:
1. ट्रांसक्रिप्ट को ध्यान से पढ़ें और समझें
2. कॉल के मुख्य 5 बिंदुओं की पहचान करें
3. ग्राहक का मुख्य उद्देश्य समझें
4. एजेंट की प्रतिक्रिया और हैंडलिंग का आकलन करें
5. कॉल के अंतिम परिणाम की पहचान करें
6. अगर कोई फॉलो-अप आवश्यक है तो उसे बताएं

JSON फॉर्मेट में जवाब दें:
{{
    "key_points": [
        "पहला मुख्य बिंदु",
        "दूसरा मुख्य बिंदु", 
        "तीसरा मुख्य बिंदु",
        "चौथा मुख्य बिंदु",
        "पांचवा मुख्य बिंदु"
    ],
    "customer_intent": "ग्राहक का मुख्य उद्देश्य",
    "agent_response": "एजेंट की प्रतिक्रिया का सारांश",
    "outcome": "कॉल का अंतिम परिणाम",
    "next_steps": "अगले कदम (यदि कोई हो)"
}}

ट्रांसक्रिप्ट:
{transcript}
        """
        
        try:
            prompt_template = ChatPromptTemplate.from_template(summary_prompt)
            chain = prompt_template | self.llm | StrOutputParser()
            
            response = chain.invoke({
                "transcript": stt_result.transcript
            })
            
            # Parse JSON response
            summary_data = self._parse_json_response(response)
            
            return CallSummary(
                key_points=summary_data.get("key_points", [])[:5],  # Ensure max 5 points
                customer_intent=summary_data.get("customer_intent", ""),
                agent_response=summary_data.get("agent_response", ""),
                outcome=summary_data.get("outcome", ""),
                next_steps=summary_data.get("next_steps")
            )
            
        except Exception as e:
            logger.error(f"Error generating call summary: {str(e)}")
            # Return default summary in case of error
            return CallSummary(
                key_points=["कॉल सारांश उत्पन्न करने में त्रुटि"],
                customer_intent="अज्ञात",
                agent_response="अज्ञात", 
                outcome="अज्ञात",
                next_steps=None
            )
    
    async def analyze_call_disposition(self, stt_result: STTResult) -> CallDisposition:
        """Analyze call disposition and satisfaction ratings"""
        logger.info(f"Analyzing call disposition from Hindi transcript in {self.output_language}")
        logger.debug(f"Using {'English' if self.output_language == 'english' else 'Hindi'} prompt template")
        
        if self.output_language == 'english':
            disposition_prompt = """
You are a call disposition analyst. You have been given a Hindi call transcript.
Please analyze the call disposition.

Disposition Categories:
- interested: Customer is showing interest
- not_interested: Customer is not showing interest
- callback_requested: Callback requested
- wrong_number: Wrong number
- busy: Busy
- no_answer: No answer
- qualified_lead: Qualified lead
- unqualified_lead: Unqualified lead
- existing_customer: Existing customer
- complaint: Complaint
- information_request: Information request

Rating Scale (1-5):
1 = Very Poor, 2 = Poor, 3 = Average, 4 = Good, 5 = Excellent

Respond in JSON format:
{{
    "disposition_type": "Category (one from above)",
    "confidence_score": 0.8,
    "customer_satisfaction": 4,
    "agent_performance": 4,
    "call_quality": 4,
    "reasons": [
        "First reason for disposition",
        "Second reason for disposition"
    ],
    "sentiment_analysis": {{
        "customer_sentiment": 0.7,
        "agent_sentiment": 0.8,
        "overall_sentiment": 0.75
    }}
}}

Transcript:
{transcript}
        """
        else:
            disposition_prompt = """
आप एक कॉल डिस्पोज़िशन एनालिस्ट हैं। आपको एक हिंदी कॉल का ट्रांसक्रिप्ट दिया गया है।
कृपया इस कॉल का डिस्पोज़िशन एनालिसिस करें।

डिस्पोज़िशन कैटेगरी:
- interested: ग्राहक रुचि दिखा रहा है
- not_interested: ग्राहक रुचि नहीं दिखा रहा
- callback_requested: कॉलबैक की मांग
- wrong_number: गलत नंबर
- busy: व्यस्त है
- no_answer: कोई जवाब नहीं
- qualified_lead: योग्य लीड
- unqualified_lead: अयोग्य लीड
- existing_customer: मौजूदा ग्राहक
- complaint: शिकायत
- information_request: जानकारी की मांग

रेटिंग स्केल (1-5):
1 = बहुत खराब, 2 = खराब, 3 = औसत, 4 = अच्छा, 5 = बहुत अच्छा

JSON फॉर्मेट में जवाब दें:
{{
    "disposition_type": "कैटेगरी (ऊपर दी गई में से एक)",
    "confidence_score": 0.8,
    "customer_satisfaction": 4,
    "agent_performance": 4,
    "call_quality": 4,
    "reasons": [
        "डिस्पोज़िशन का पहला कारण",
        "डिस्पोज़िशन का दूसरा कारण"
    ],
    "sentiment_analysis": {{
        "customer_sentiment": 0.7,
        "agent_sentiment": 0.8,
        "overall_sentiment": 0.75
    }}
}}

ट्रांसक्रिप्ट:
{transcript}
        """
        
        try:
            prompt_template = ChatPromptTemplate.from_template(disposition_prompt)
            chain = prompt_template | self.llm | StrOutputParser()
            
            response = chain.invoke({
                "transcript": stt_result.transcript
            })
            
            # Parse JSON response
            disposition_data = self._parse_json_response(response)
            
            # Validate and map disposition type
            disposition_type_str = disposition_data.get("disposition_type", "information_request")
            disposition_type = self._map_disposition_type(disposition_type_str)
            
            return CallDisposition(
                disposition_type=disposition_type,
                confidence_score=min(max(disposition_data.get("confidence_score", 0.5), 0.0), 1.0),
                customer_satisfaction=min(max(disposition_data.get("customer_satisfaction", 3), 1), 5),
                agent_performance=min(max(disposition_data.get("agent_performance", 3), 1), 5),
                call_quality=min(max(disposition_data.get("call_quality", 3), 1), 5),
                reasons=disposition_data.get("reasons", [])[:3],  # Max 3 reasons
                sentiment_analysis=disposition_data.get("sentiment_analysis", {
                    "customer_sentiment": 0.5,
                    "agent_sentiment": 0.5,
                    "overall_sentiment": 0.5
                })
            )
            
        except Exception as e:
            logger.error(f"Error analyzing call disposition: {str(e)}")
            # Return default disposition in case of error
            return CallDisposition(
                disposition_type=CallDispositionType.INFORMATION_REQUEST,
                confidence_score=0.5,
                customer_satisfaction=3,
                agent_performance=3,
                call_quality=3,
                reasons=["एनालिसिस में त्रुटि"],
                sentiment_analysis={
                    "customer_sentiment": 0.5,
                    "agent_sentiment": 0.5,
                    "overall_sentiment": 0.5
                }
            )
    
    def _parse_json_response(self, response: str) -> Dict[str, Any]:
        """Parse JSON response from LLM with error handling"""
        try:
            # Clean up the response
            cleaned_response = response.strip()
            
            # Extract JSON from code blocks if present
            if "```json" in cleaned_response:
                start_idx = cleaned_response.find("```json") + 7
                end_idx = cleaned_response.find("```", start_idx)
                if end_idx > start_idx:
                    cleaned_response = cleaned_response[start_idx:end_idx].strip()
            elif "```" in cleaned_response:
                start_idx = cleaned_response.find("```") + 3
                end_idx = cleaned_response.find("```", start_idx)
                if end_idx > start_idx:
                    cleaned_response = cleaned_response[start_idx:end_idx].strip()
            
            # Try to find JSON-like structure
            if not cleaned_response.startswith("{"):
                start_idx = cleaned_response.find("{")
                end_idx = cleaned_response.rfind("}") + 1
                if start_idx >= 0 and end_idx > start_idx:
                    cleaned_response = cleaned_response[start_idx:end_idx].strip()
            
            return json.loads(cleaned_response)
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing error: {str(e)}")
            logger.error(f"Raw response: {response}")
            return {}
    
    def _map_disposition_type(self, disposition_str: str) -> CallDispositionType:
        """Map disposition string to enum type"""
        disposition_mapping = {
            "interested": CallDispositionType.INTERESTED,
            "not_interested": CallDispositionType.NOT_INTERESTED,
            "callback_requested": CallDispositionType.CALLBACK_REQUESTED,
            "wrong_number": CallDispositionType.WRONG_NUMBER,
            "busy": CallDispositionType.BUSY,
            "no_answer": CallDispositionType.NO_ANSWER,
            "qualified_lead": CallDispositionType.QUALIFIED_LEAD,
            "unqualified_lead": CallDispositionType.UNQUALIFIED_LEAD,
            "existing_customer": CallDispositionType.EXISTING_CUSTOMER,
            "complaint": CallDispositionType.COMPLAINT,
            "information_request": CallDispositionType.INFORMATION_REQUEST,
        }
        
        # Try exact match first
        if disposition_str in disposition_mapping:
            return disposition_mapping[disposition_str]
        
        # Try partial matching
        for key, value in disposition_mapping.items():
            if key in disposition_str.lower():
                return value
        
        # Default fallback
        return CallDispositionType.INFORMATION_REQUEST


class CallInsightsService:
    """Service for generating additional insights from call analysis"""
    
    def __init__(self, output_language='english'):
        self.analysis_service = HindiCallAnalysisService(output_language)
    
    async def generate_comprehensive_analysis(self, stt_result: STTResult) -> Dict[str, Any]:
        """Generate comprehensive analysis including summary and disposition"""
        logger.info("Starting comprehensive call analysis")
        
        # Run summary and disposition analysis concurrently
        summary_task = asyncio.create_task(
            self.analysis_service.generate_call_summary(stt_result)
        )
        disposition_task = asyncio.create_task(
            self.analysis_service.analyze_call_disposition(stt_result)
        )
        
        try:
            summary, disposition = await asyncio.gather(summary_task, disposition_task)
            
            # Generate additional insights
            insights = {
                "analysis_timestamp": datetime.now(pytz.timezone('Asia/Kolkata')).isoformat(),
                "transcript_quality": self._assess_transcript_quality(stt_result),
                "call_duration_insights": self._analyze_call_duration(stt_result),
                "language_insights": self._analyze_language_patterns(stt_result.transcript),
                "recommendation": self._generate_recommendations(summary, disposition)
            }
            
            return {
                "summary": summary,
                "disposition": disposition,
                "insights": insights
            }
            
        except Exception as e:
            logger.error(f"Error in comprehensive analysis: {str(e)}")
            raise
    
    def _assess_transcript_quality(self, stt_result: STTResult) -> Dict[str, Any]:
        """Assess the quality of the transcript"""
        return {
            "confidence_score": stt_result.confidence,
            "word_count": stt_result.word_count,
            "engine_used": stt_result.engine_used.value,
            "processing_time": stt_result.processing_time,
            "quality_rating": "high" if stt_result.confidence > 0.8 else "medium" if stt_result.confidence > 0.6 else "low"
        }
    
    def _analyze_call_duration(self, stt_result: STTResult) -> Dict[str, Any]:
        """Analyze call duration patterns"""
        audio_duration = stt_result.metadata.get("audio_duration", 0)
        
        if audio_duration < 60:
            duration_category = "very_short"
        elif audio_duration < 300:
            duration_category = "short"
        elif audio_duration < 600:
            duration_category = "medium"
        elif audio_duration < 1200:
            duration_category = "long"
        else:
            duration_category = "very_long"
        
        return {
            "duration_seconds": audio_duration,
            "duration_category": duration_category,
            "speech_rate": stt_result.word_count / (audio_duration / 60) if audio_duration > 0 else 0
        }
    
    def _analyze_language_patterns(self, transcript: str) -> Dict[str, Any]:
        """Analyze language patterns in the transcript"""
        if not transcript:
            return {"analysis": "empty_transcript"}
        
        # Basic analysis
        word_count = len(transcript.split())
        sentence_count = len([s for s in transcript.split('.') if s.strip()])
        
        # Hindi language patterns (basic)
        hindi_markers = ['है', 'हैं', 'का', 'की', 'के', 'में', 'से', 'को', 'आप', 'मैं']
        hindi_word_count = sum(1 for word in transcript.split() if any(marker in word for marker in hindi_markers))
        
        return {
            "total_words": word_count,
            "estimated_sentences": sentence_count,
            "avg_words_per_sentence": word_count / sentence_count if sentence_count > 0 else 0,
            "hindi_content_ratio": hindi_word_count / word_count if word_count > 0 else 0,
            "language_complexity": "high" if word_count / sentence_count > 15 else "medium" if word_count / sentence_count > 8 else "low"
        }
    
    def _generate_recommendations(self, summary: CallSummary, disposition: CallDisposition) -> List[str]:
        """Generate recommendations based on analysis"""
        recommendations = []
        
        # Based on disposition
        if disposition.disposition_type == CallDispositionType.INTERESTED:
            recommendations.append("ग्राहक रुचि दिखा रहा है - तुरंत फॉलो-अप करें")
        elif disposition.disposition_type == CallDispositionType.CALLBACK_REQUESTED:
            recommendations.append("कॉलबैक शेड्यूल करें और रिमाइंडर सेट करें")
        elif disposition.disposition_type == CallDispositionType.COMPLAINT:
            recommendations.append("शिकायत को प्राथमिकता दें और एस्केलेशन प्रक्रिया शुरू करें")
        
        # Based on satisfaction scores
        if disposition.customer_satisfaction <= 2:
            recommendations.append("ग्राहक संतुष्टि कम है - सुधार के लिए फॉलो-अप आवश्यक")
        
        if disposition.agent_performance <= 2:
            recommendations.append("एजेंट प्रदर्शन सुधार की आवश्यता - अतिरिक्त प्रशिक्षण प्रदान करें")
        
        # Based on next steps
        if summary.next_steps:
            recommendations.append(f"अगले कदम: {summary.next_steps}")
        
        return recommendations if recommendations else ["कोई विशेष सिफारिश नहीं"]


# Factory function
def create_analysis_service(output_language='english') -> CallInsightsService:
    """Factory function to create call insights service"""
    return CallInsightsService(output_language)