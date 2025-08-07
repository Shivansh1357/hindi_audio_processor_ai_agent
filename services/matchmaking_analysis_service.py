"""
Enhanced analysis service specifically designed for matchmaking business
"""

import logging
import json
import asyncio
from typing import Dict, Any, Optional

from langchain_aws import ChatBedrockConverse
from langchain.prompts import ChatPromptTemplate

from config.settings import settings
from models.audio_models import STTResult, CallDisposition, CallDispositionType
from models.matchmaking_models import (
    MatchmakingCallSummary, CustomerProfile, MatchmakingPreferences, 
    UrgencyAnalysis, BusinessIntelligence
)

logger = logging.getLogger(__name__)


class MatchmakingAnalysisService:
    """Enhanced analysis service for matchmaking business calls"""
    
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
    
    async def generate_comprehensive_matchmaking_analysis(self, stt_result: STTResult) -> MatchmakingCallSummary:
        """Generate comprehensive matchmaking analysis from Hindi transcript"""
        logger.info(f"Generating comprehensive matchmaking analysis in {self.output_language}")
        
        if self.output_language == 'english':
            analysis_prompt = self._get_english_analysis_prompt()
        else:
            analysis_prompt = self._get_hindi_analysis_prompt()
        
        try:
            # Create prompt template
            prompt_template = ChatPromptTemplate.from_template(analysis_prompt)
            
            # Generate analysis
            chain = prompt_template | self.llm
            response = await chain.ainvoke({"transcript": stt_result.transcript})
            
            logger.info("Successfully generated matchmaking analysis")
            
            # Parse the JSON response
            try:
                # Clean the response content - remove markdown code blocks if present
                response_text = response.content.strip()
                if response_text.startswith('```json'):
                    response_text = response_text[7:]  # Remove ```json
                if response_text.endswith('```'):
                    response_text = response_text[:-3]  # Remove ```
                response_text = response_text.strip()
                
                analysis_data = json.loads(response_text)
                return self._parse_analysis_response(analysis_data)
            except json.JSONDecodeError as e:
                logger.error(f"JSON parsing error: {e}")
                logger.error(f"Raw response: {response.content}")
                return self._create_fallback_analysis()
                
        except Exception as e:
            logger.error(f"Error generating matchmaking analysis: {e}")
            return self._create_fallback_analysis()
    
    def _get_english_analysis_prompt(self) -> str:
        """Get English analysis prompt for matchmaking business"""
        return """
You are an expert matchmaking business analyst. Analyze this Hindi call transcript from a marriage/matchmaking service and provide comprehensive insights.

Instructions:
1. Extract customer profile information (age, education, profession, location, family background)
2. Identify matchmaking preferences (partner requirements, location, cultural needs)
3. Assess urgency and seriousness of the customer
4. Provide business intelligence and recommendations
5. Create a 50-100 word concise summary

Respond in JSON format:
{{
    "concise_summary": "50-100 word summary of the call",
    "customer_intent": "Primary purpose of the call",
    "agent_response": "How the agent handled the call",
    "outcome": "Final outcome of the call",
    "next_steps": "Follow-up actions needed",
    
    "customer_profile": {{
        "age_group": "Estimated age group (e.g., 25-30)",
        "education_level": "Education indicators",
        "profession": "Professional background",
        "location": "Location preferences/current location",
        "family_background": "Family background indicators",
        "communication_style": "Communication assessment"
    }},
    
    "matchmaking_preferences": {{
        "partner_age_range": "Preferred partner age",
        "education_preference": "Educational requirements",
        "profession_preference": "Professional preferences",
        "location_preference": "Location preferences",
        "cultural_requirements": "Cultural/religious needs",
        "other_preferences": "Other specific requirements"
    }},
    
    "urgency_analysis": {{
        "urgency_level": 3,
        "seriousness_score": 4,
        "timeline_expectation": "Expected timeline",
        "budget_indicators": "Budget-related signals",
        "decision_authority": "Who makes decisions"
    }},
    
    "business_intelligence": {{
        "lead_quality_score": 4,
        "conversion_probability": 0.7,
        "recommended_service_tier": "Premium/Standard/Basic",
        "follow_up_priority": "High/Medium/Low",
        "follow_up_recommendations": [
            "Specific action 1",
            "Specific action 2"
        ],
        "potential_objections": [
            "Potential concern 1",
            "Potential concern 2"
        ]
    }}
}}

Transcript:
{transcript}
        """
    
    def _get_hindi_analysis_prompt(self) -> str:
        """Get Hindi analysis prompt for matchmaking business"""
        return """
आप एक विशेषज्ञ मैचमेकिंग बिजनेस एनालिस्ट हैं। इस हिंदी कॉल ट्रांसक्रिप्ट का विश्लेषण करें जो एक विवाह/मैचमेकिंग सेवा से है और व्यापक अंतर्दृष्टि प्रदान करें।

निर्देश:
1. ग्राहक प्रोफाइल जानकारी निकालें (उम्र, शिक्षा, पेशा, स्थान, पारिवारिक पृष्ठभूमि)
2. मैचमेकिंग प्राथमिकताएं पहचानें (पार्टनर आवश्यकताएं, स्थान, सांस्कृतिक जरूरतें)
3. ग्राहक की तात्कालिकता और गंभीरता का आकलन करें
4. व्यावसायिक बुद्धिमत्ता और सिफारिशें प्रदान करें
5. 50-100 शब्दों का संक्षिप्त सारांश बनाएं

JSON फॉर्मेट में जवाब दें:
{{
    "concise_summary": "कॉल का 50-100 शब्दों का सारांश",
    "customer_intent": "कॉल का मुख्य उद्देश्य",
    "agent_response": "एजेंट ने कॉल को कैसे संभाला",
    "outcome": "कॉल का अंतिम परिणाम",
    "next_steps": "आवश्यक फॉलो-अप कार्य",
    
    "customer_profile": {{
        "age_group": "अनुमानित आयु समूह (जैसे 25-30)",
        "education_level": "शिक्षा संकेतक",
        "profession": "पेशेवर पृष्ठभूमि",
        "location": "स्थान प्राथमिकताएं/वर्तमान स्थान",
        "family_background": "पारिवारिक पृष्ठभूमि संकेतक",
        "communication_style": "संचार मूल्यांकन"
    }},
    
    "matchmaking_preferences": {{
        "partner_age_range": "पसंदीदा पार्टनर की उम्र",
        "education_preference": "शैक्षणिक आवश्यकताएं",
        "profession_preference": "पेशेवर प्राथमिकताएं",
        "location_preference": "स्थान प्राथमिकताएं",
        "cultural_requirements": "सांस्कृतिक/धार्मिक जरूरतें",
        "other_preferences": "अन्य विशिष्ट आवश्यकताएं"
    }},
    
    "urgency_analysis": {{
        "urgency_level": 3,
        "seriousness_score": 4,
        "timeline_expectation": "अपेक्षित समयसीमा",
        "budget_indicators": "बजट संबंधी संकेत",
        "decision_authority": "निर्णय कौन लेता है"
    }},
    
    "business_intelligence": {{
        "lead_quality_score": 4,
        "conversion_probability": 0.7,
        "recommended_service_tier": "प्रीमियम/स्टैंडर्ड/बेसिक",
        "follow_up_priority": "उच्च/मध्यम/निम्न",
        "follow_up_recommendations": [
            "विशिष्ट कार्य 1",
            "विशिष्ट कार्य 2"
        ],
        "potential_objections": [
            "संभावित चिंता 1",
            "संभावित चिंता 2"
        ]
    }}
}}

ट्रांसक्रिप्ट:
{transcript}
        """
    
    def _parse_analysis_response(self, analysis_data: Dict[str, Any]) -> MatchmakingCallSummary:
        """Parse the analysis response into structured models"""
        try:
            return MatchmakingCallSummary(
                concise_summary=analysis_data.get("concise_summary", "Summary not available"),
                customer_intent=analysis_data.get("customer_intent", "Intent not identified"),
                agent_response=analysis_data.get("agent_response", "Agent response not analyzed"),
                outcome=analysis_data.get("outcome", "Outcome not determined"),
                next_steps=analysis_data.get("next_steps"),
                
                customer_profile=CustomerProfile(**analysis_data.get("customer_profile", {})),
                matchmaking_preferences=MatchmakingPreferences(**analysis_data.get("matchmaking_preferences", {})),
                urgency_analysis=UrgencyAnalysis(
                    urgency_level=max(1, min(5, analysis_data.get("urgency_analysis", {}).get("urgency_level", 3))),
                    seriousness_score=max(1, min(5, analysis_data.get("urgency_analysis", {}).get("seriousness_score", 3))),
                    timeline_expectation=analysis_data.get("urgency_analysis", {}).get("timeline_expectation"),
                    budget_indicators=analysis_data.get("urgency_analysis", {}).get("budget_indicators"),
                    decision_authority=analysis_data.get("urgency_analysis", {}).get("decision_authority")
                ),
                business_intelligence=BusinessIntelligence(
                    lead_quality_score=max(1, min(5, analysis_data.get("business_intelligence", {}).get("lead_quality_score", 3))),
                    conversion_probability=max(0.0, min(1.0, analysis_data.get("business_intelligence", {}).get("conversion_probability", 0.5))),
                    recommended_service_tier=analysis_data.get("business_intelligence", {}).get("recommended_service_tier"),
                    follow_up_priority=analysis_data.get("business_intelligence", {}).get("follow_up_priority", "Medium"),
                    follow_up_recommendations=analysis_data.get("business_intelligence", {}).get("follow_up_recommendations", []),
                    potential_objections=analysis_data.get("business_intelligence", {}).get("potential_objections", [])
                )
            )
        except Exception as e:
            logger.error(f"Error parsing analysis response: {e}")
            return self._create_fallback_analysis()
    
    def _create_fallback_analysis(self) -> MatchmakingCallSummary:
        """Create fallback analysis when parsing fails"""
        return MatchmakingCallSummary(
            concise_summary="Analysis could not be completed due to processing error.",
            customer_intent="Unable to determine customer intent",
            agent_response="Agent response analysis failed",
            outcome="Call outcome could not be determined",
            next_steps="Manual review required",
            
            customer_profile=CustomerProfile(),
            matchmaking_preferences=MatchmakingPreferences(),
            urgency_analysis=UrgencyAnalysis(
                urgency_level=3,
                seriousness_score=3
            ),
            business_intelligence=BusinessIntelligence(
                lead_quality_score=3,
                conversion_probability=0.5,
                follow_up_priority="Medium",
                follow_up_recommendations=["Manual review required"],
                potential_objections=[]
            )
        )


def create_matchmaking_analysis_service(output_language='english') -> MatchmakingAnalysisService:
    """Factory function to create matchmaking analysis service"""
    return MatchmakingAnalysisService(output_language)