"""
Enhanced data models for matchmaking business analysis
"""

from typing import Dict, Any, List, Optional, Union
from pydantic import BaseModel, Field
from datetime import datetime
from enum import Enum


class CustomerProfile(BaseModel):
    """Customer profile analysis for matchmaking"""
    age_group: Optional[str] = Field(default=None, description="Estimated age group (20-25, 26-30, etc.)")
    education_level: Optional[str] = Field(default=None, description="Education indicators from call")
    profession: Optional[str] = Field(default=None, description="Professional background hints")
    location: Optional[str] = Field(default=None, description="Location preferences or current location")
    family_background: Optional[str] = Field(default=None, description="Family background indicators")
    communication_style: Optional[str] = Field(default=None, description="Communication style assessment")


class MatchmakingPreferences(BaseModel):
    """Customer's matchmaking preferences"""
    partner_age_range: Optional[str] = Field(default=None, description="Preferred partner age range")
    education_preference: Optional[str] = Field(default=None, description="Educational requirements for partner")
    profession_preference: Optional[str] = Field(default=None, description="Professional preferences")
    location_preference: Optional[str] = Field(default=None, description="Location preferences")
    cultural_requirements: Optional[str] = Field(default=None, description="Cultural/religious requirements")
    other_preferences: Optional[str] = Field(default=None, description="Other specific preferences mentioned")


class UrgencyAnalysis(BaseModel):
    """Customer urgency and intent analysis"""
    urgency_level: int = Field(description="Urgency level 1-5 (1=not urgent, 5=very urgent)", ge=1, le=5)
    seriousness_score: int = Field(description="How serious is the customer 1-5", ge=1, le=5)
    timeline_expectation: Optional[str] = Field(default=None, description="Expected timeline for finding match")
    budget_indicators: Optional[str] = Field(default=None, description="Budget-related indicators")
    decision_authority: Optional[str] = Field(default=None, description="Who makes the final decision")


class BusinessIntelligence(BaseModel):
    """Business intelligence and recommendations"""
    lead_quality_score: int = Field(description="Lead quality score 1-5", ge=1, le=5)
    conversion_probability: float = Field(description="Probability of conversion 0-1", ge=0, le=1)
    recommended_service_tier: Optional[str] = Field(default=None, description="Recommended service package")
    follow_up_priority: str = Field(description="Follow-up priority: High/Medium/Low")
    follow_up_recommendations: List[str] = Field(description="Specific follow-up actions")
    potential_objections: List[str] = Field(default_factory=list, description="Potential objections to address")


class MatchmakingCallSummary(BaseModel):
    """Enhanced call summary for matchmaking business"""
    concise_summary: str = Field(description="50-100 word summary of the call")
    customer_intent: str = Field(description="Primary intent or purpose of the customer's call")
    agent_response: str = Field(description="Summary of how the agent handled the call")
    outcome: str = Field(description="Final outcome or result of the call")
    next_steps: Optional[str] = Field(default=None, description="Any follow-up actions required")
    
    # Matchmaking-specific fields
    customer_profile: CustomerProfile = Field(description="Customer profile analysis")
    matchmaking_preferences: MatchmakingPreferences = Field(description="Customer's matchmaking preferences")
    urgency_analysis: UrgencyAnalysis = Field(description="Urgency and intent analysis")
    business_intelligence: BusinessIntelligence = Field(description="Business intelligence and recommendations")


class WebUIResponse(BaseModel):
    """Response model for web UI"""
    success: bool
    message: str
    job_id: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class ProcessingJob(BaseModel):
    """Processing job tracking for web UI"""
    job_id: str
    filename: str
    status: str  # pending, processing, completed, failed
    created_at: datetime = Field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    output_language: str = Field(default="english")