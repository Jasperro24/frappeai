"""
Priority assignment and urgency analysis using Claude
"""

import frappe
import anthropic
import time
import re
from typing import Dict, Any, Optional


def analyze_priority(content: str, subject: str, customer_data: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Analyze urgency and determine priority

    Args:
        content: Ticket description
        subject: Ticket subject
        customer_data: Optional customer information

    Returns:
        dict with priority analysis results
    """
    settings = frappe.get_single('AI Settings')

    if not settings.enable_auto_priority:
        return {}

    api_key = settings.get_password('anthropic_api_key')
    if not api_key:
        return {}

    client = anthropic.Anthropic(api_key=api_key)
    model = settings.priority_analysis_model or "claude-3-5-haiku-20241022"

    # Default customer data if not provided
    if not customer_data:
        customer_data = {
            'tier': 'Standard',
            'sla_hours': 24,
            'ticket_count': 0,
            'email': 'unknown@example.com'
        }

    prompt = build_priority_prompt(content, subject, customer_data)

    start_time = time.time()

    try:
        response = client.messages.create(
            model=model,
            max_tokens=1536,
            messages=[{"role": "user", "content": prompt}]
        )

        processing_time = int((time.time() - start_time) * 1000)

        # Parse priority analysis from response
        result = parse_priority_response(response.content[0].text)

        # Calculate composite priority score
        priority_level, urgency_level = calculate_priority_score(
            result.get('urgency_score', 5),
            result.get('sentiment', 'neutral'),
            customer_data.get('tier', 'Standard')
        )

        result['priority'] = priority_level
        result['urgency_level'] = urgency_level

        # Log performance
        log_priority_performance(
            model=model,
            processing_time_ms=processing_time,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            success=True
        )

        return result

    except Exception as e:
        frappe.log_error(f"Priority analysis failed: {str(e)}", "Priority Analysis Error")
        return {}


def build_priority_prompt(content: str, subject: str, customer_data: Dict) -> str:
    """Build priority analysis prompt"""

    prompt = f"""Analyze this customer support email and determine its priority level.

<urgency_factors>
Consider these signals:
- Explicit time language: "urgent", "ASAP", "immediately", "critical", "emergency"
- Business impact indicators: "revenue loss", "service outage", "security breach", "data loss", "production down"
- Sentiment intensity: frustration, anger, desperation in tone
- Scope: single user vs. team/organization-wide impact
- Compliance/legal: contract violations, SLA breaches, regulatory issues
- Blocking work: preventing team from working or using critical features
</urgency_factors>

<customer_context>
Customer Tier: {customer_data.get('tier', 'Standard')}
Contract SLA: {customer_data.get('sla_hours', 24)} hour response time
Previous tickets: {customer_data.get('ticket_count', 0)} tickets in last 30 days
</customer_context>

<email>
From: {customer_data.get('email', 'unknown@example.com')}
Subject: {subject}
Body: {content}
</email>

Provide your analysis in this format:

<analysis>
    <urgency_score>1-10</urgency_score>
    <urgency_level>low|medium|high|critical</urgency_level>
    <sentiment>positive|neutral|negative|very_negative</sentiment>
    <sentiment_intensity>1-10</sentiment_intensity>
    <key_indicators>List specific phrases or factors that influenced this rating</key_indicators>
    <business_impact>Describe potential impact if not resolved quickly</business_impact>
    <recommended_response_time>e.g., "within 1 hour", "within 4 hours"</recommended_response_time>
    <escalation_recommended>yes|no</escalation_recommended>
    <reasoning>Explain the priority determination logic</reasoning>
</analysis>

Be objective and consistent in your scoring."""

    return prompt


def parse_priority_response(response_text: str) -> Dict[str, Any]:
    """
    Parse Claude's priority analysis response

    Args:
        response_text: Claude's response text

    Returns:
        dict with priority analysis data
    """
    result = {
        'urgency_score': 5,
        'urgency_level': 'medium',
        'sentiment': 'neutral',
        'sentiment_intensity': 5,
        'key_indicators': '',
        'business_impact': '',
        'recommended_response_time': '',
        'escalation_recommended': False,
        'reasoning': ''
    }

    # Extract urgency score
    score_match = re.search(r'<urgency_score>(\d+)</urgency_score>', response_text, re.IGNORECASE)
    if score_match:
        result['urgency_score'] = int(score_match.group(1))

    # Extract urgency level
    level_match = re.search(r'<urgency_level>(.+?)</urgency_level>', response_text, re.IGNORECASE)
    if level_match:
        result['urgency_level'] = level_match.group(1).strip().lower()

    # Extract sentiment
    sentiment_match = re.search(r'<sentiment>(.+?)</sentiment>', response_text, re.IGNORECASE)
    if sentiment_match:
        result['sentiment'] = sentiment_match.group(1).strip()

    # Extract sentiment intensity
    intensity_match = re.search(r'<sentiment_intensity>(\d+)</sentiment_intensity>', response_text, re.IGNORECASE)
    if intensity_match:
        result['sentiment_intensity'] = int(intensity_match.group(1))

    # Extract key indicators
    indicators_match = re.search(r'<key_indicators>(.+?)</key_indicators>', response_text, re.IGNORECASE | re.DOTALL)
    if indicators_match:
        result['key_indicators'] = indicators_match.group(1).strip()

    # Extract business impact
    impact_match = re.search(r'<business_impact>(.+?)</business_impact>', response_text, re.IGNORECASE | re.DOTALL)
    if impact_match:
        result['business_impact'] = impact_match.group(1).strip()

    # Extract recommended response time
    time_match = re.search(r'<recommended_response_time>(.+?)</recommended_response_time>', response_text, re.IGNORECASE)
    if time_match:
        result['recommended_response_time'] = time_match.group(1).strip()

    # Extract escalation recommendation
    escalation_match = re.search(r'<escalation_recommended>(yes|no)</escalation_recommended>', response_text, re.IGNORECASE)
    if escalation_match:
        result['escalation_recommended'] = escalation_match.group(1).lower() == 'yes'

    # Extract reasoning
    reasoning_match = re.search(r'<reasoning>(.+?)</reasoning>', response_text, re.IGNORECASE | re.DOTALL)
    if reasoning_match:
        result['reasoning'] = reasoning_match.group(1).strip()

    return result


def calculate_priority_score(urgency_score: int, sentiment: str, customer_tier: str) -> tuple:
    """
    Calculate weighted priority score

    Args:
        urgency_score: Urgency score from 1-10
        sentiment: Sentiment (positive, neutral, negative, very_negative)
        customer_tier: Customer tier (Enterprise, Professional, Standard, Free)

    Returns:
        tuple of (priority_level, urgency_level)
    """
    # Base weights
    urgency_weight = 0.40
    sentiment_weight = 0.30
    customer_weight = 0.30

    # Customer tier multipliers
    tier_multipliers = {
        "Enterprise": 1.3,
        "Professional": 1.1,
        "Standard": 1.0,
        "Free": 0.8
    }

    # Sentiment intensity to score (1-10)
    sentiment_scores = {
        "very_negative": 9,
        "very negative": 9,
        "negative": 7,
        "neutral": 5,
        "positive": 3
    }

    tier_multiplier = tier_multipliers.get(customer_tier, 1.0)
    sentiment_score = sentiment_scores.get(sentiment.lower(), 5)

    # Calculate composite score
    raw_score = (
        urgency_score * urgency_weight +
        sentiment_score * sentiment_weight +
        (tier_multiplier * 10) * customer_weight
    )

    # Map to priority levels
    if raw_score >= 8.5:
        return "Critical", "Urgent"
    elif raw_score >= 6.5:
        return "High", "High"
    elif raw_score >= 4.5:
        return "Medium", "Medium"
    else:
        return "Low", "Low"


def log_priority_performance(
    model: str,
    processing_time_ms: int,
    input_tokens: int,
    output_tokens: int,
    success: bool
):
    """Log priority analysis performance metrics"""

    # Calculate costs
    pricing = {
        'claude-3-5-haiku-20241022': {'input': 1.00, 'output': 5.00},
        'claud-3-5-sonnet-20241022': {'input': 3.00, 'output': 15.00}
    }

    rates = pricing.get(model, pricing['claude-3-5-haiku-20241022'])

    input_cost = (input_tokens / 1_000_000) * rates['input']
    output_cost = (output_tokens / 1_000_000) * rates['output']

    log_entry = frappe.get_doc({
        'doctype': 'AI Performance Log',
        'operation_type': 'Priority Analysis',
        'model_used': model,
        'processing_time_ms': processing_time_ms,
        'input_tokens': input_tokens,
        'output_tokens': output_tokens,
        'input_cost': input_cost,
        'output_cost': output_cost,
        'success': success
    })

    log_entry.insert(ignore_permissions=True)
    frappe.db.commit()
