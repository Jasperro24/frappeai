"""
Ticket classification and categorization using Claude
"""

import frappe
import anthropic
import time
import re
from typing import Dict, Any

# Define category hierarchy
TICKET_CATEGORIES = {
    "Technical Issue": [
        "Bug Report",
        "Performance Problem",
        "Integration Issue",
        "API Error",
        "Installation Issue"
    ],
    "Account Management": [
        "Password Reset",
        "Profile Update",
        "Access Rights",
        "Account Closure",
        "Login Issue"
    ],
    "Billing": [
        "Invoice Inquiry",
        "Payment Failed",
        "Refund Request",
        "Subscription Change",
        "Pricing Question"
    ],
    "Product Information": [
        "Feature Request",
        "Usage Question",
        "Compatibility",
        "Documentation",
        "Training Request"
    ],
    "Order Related": [
        "Order Status",
        "Shipping Question",
        "Returns",
        "Order Modification",
        "Cancellation"
    ]
}


def classify_ticket(content: str, subject: str) -> Dict[str, Any]:
    """
    Classify ticket into category and subcategory

    Args:
        content: Ticket description
        subject: Ticket subject

    Returns:
        dict with classification results
    """
    settings = frappe.get_single('AI Settings')

    if not settings.enable_auto_categorization:
        return {}

    api_key = settings.get_password('anthropic_api_key')
    if not api_key:
        return {}

    client = anthropic.Anthropic(api_key=api_key)
    model = settings.classification_model or "claude-3-5-haiku-20241022"

    prompt = build_classification_prompt(content, subject)

    start_time = time.time()

    try:
        response = client.messages.create(
            model=model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}]
        )

        processing_time = int((time.time() - start_time) * 1000)

        # Parse classification from response
        result = parse_classification_response(response.content[0].text)

        # Log performance
        log_classification_performance(
            model=model,
            processing_time_ms=processing_time,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            success=True
        )

        return result

    except Exception as e:
        frappe.log_error(f"Classification failed: {str(e)}", "Classification Error")
        return {}


def build_classification_prompt(content: str, subject: str) -> str:
    """Build classification prompt with categories and examples"""

    # Build category list
    category_list = "\n".join([
        f"- {cat}: {', '.join(subcats)}"
        for cat, subcats in TICKET_CATEGORIES.items()
    ])

    prompt = f"""You are a customer support ticket classification system. Analyze the ticket and classify it into the appropriate category and subcategory.

<categories>
{category_list}
</categories>

<examples>
<example>
<ticket>My payment was declined but I was still charged twice.</ticket>
<reasoning>This involves a failed payment transaction followed by duplicate charges. The primary issue is billing-related with potential financial impact. Classification: Billing - Payment Failed.</reasoning>
<classification>
    <category>Billing</category>
    <subcategory>Payment Failed</subcategory>
    <confidence>95</confidence>
</classification>
</example>

<example>
<ticket>How do I integrate your REST API with Salesforce? Getting 401 errors.</ticket>
<reasoning>This is a technical integration question involving API authentication issues (401 errors). Requires developer knowledge. Classification: Technical Issue - Integration Issue.</reasoning>
<classification>
    <category>Technical Issue</category>
    <subcategory>Integration Issue</subcategory>
    <confidence>98</confidence>
</classification>
</example>

<example>
<ticket>I can't log into my account after the password reset email.</ticket>
<reasoning>Authentication problem preventing account access after password reset attempt. Account management issue. Classification: Account Management - Password Reset.</reasoning>
<classification>
    <category>Account Management</category>
    <subcategory>Password Reset</subcategory>
    <confidence>92</confidence>
</classification>
</example>

<example>
<ticket>Where can I find documentation on how to export data?</ticket>
<reasoning>This is a question about finding documentation and learning how to use a feature. Product information request. Classification: Product Information - Documentation.</reasoning>
<classification>
    <category>Product Information</category>
    <subcategory>Documentation</subcategory>
    <confidence>90</confidence>
</classification>
</example>

<example>
<ticket>My order #12345 hasn't arrived yet and it's been 10 days.</ticket>
<reasoning>Customer inquiring about delivery status of a specific order. Order-related issue focused on shipping. Classification: Order Related - Shipping Question.</reasoning>
<classification>
    <category>Order Related</category>
    <subcategory>Shipping Question</subcategory>
    <confidence>94</confidence>
</classification>
</example>
</examples>

Now classify this ticket. Provide your reasoning, then the classification in the same XML format.

<ticket>
Subject: {subject}
Content: {content}
</ticket>"""

    return prompt


def parse_classification_response(response_text: str) -> Dict[str, Any]:
    """
    Parse Claude's classification response

    Args:
        response_text: Claude's response text

    Returns:
        dict with category, subcategory, confidence, and reasoning
    """
    result = {
        'category': None,
        'subcategory': None,
        'confidence': 0,
        'reasoning': ''
    }

    # Extract category
    category_match = re.search(r'<category>(.+?)</category>', response_text, re.IGNORECASE | re.DOTALL)
    if category_match:
        result['category'] = category_match.group(1).strip()

    # Extract subcategory
    subcategory_match = re.search(r'<subcategory>(.+?)</subcategory>', response_text, re.IGNORECASE | re.DOTALL)
    if subcategory_match:
        result['subcategory'] = subcategory_match.group(1).strip()

    # Extract confidence
    confidence_match = re.search(r'<confidence>(\d+)</confidence>', response_text, re.IGNORECASE)
    if confidence_match:
        result['confidence'] = int(confidence_match.group(1))

    # Extract reasoning
    reasoning_match = re.search(r'<reasoning>(.+?)</reasoning>', response_text, re.IGNORECASE | re.DOTALL)
    if reasoning_match:
        result['reasoning'] = reasoning_match.group(1).strip()

    return result


def route_ticket_to_queue(classification: Dict, urgency: str, customer_tier: str = "Standard") -> str:
    """
    Map AI classification to agent queue

    Args:
        classification: Classification results
        urgency: Urgency level (low, medium, high, critical)
        customer_tier: Customer tier (Enterprise, Professional, Standard, Free)

    Returns:
        str: Queue/team name
    """
    # Define routing matrix
    routing_rules = {
        ("Technical Issue", "critical"): "Engineering Tier 3",
        ("Technical Issue", "high"): "Technical Tier 2",
        ("Technical Issue", "medium"): "Technical Tier 1",
        ("Technical Issue", "low"): "Technical Tier 1",
        ("Billing", "critical"): "Billing Senior",
        ("Billing", "high"): "Billing Senior",
        ("Billing", "medium"): "Billing Team",
        ("Billing", "low"): "Billing Team",
        ("Account Management", "*"): "Account Support",
        ("Product Information", "*"): "Product Specialists",
        ("Order Related", "*"): "Order Support Team"
    }

    # Check for VIP customer override
    if customer_tier == "Enterprise":
        return "VIP Support Team"

    category = classification.get('category')

    # Try exact match first, then wildcard
    queue = routing_rules.get(
        (category, urgency.lower()),
        routing_rules.get((category, "*"), "General Support")
    )

    return queue


def log_classification_performance(
    model: str,
    processing_time_ms: int,
    input_tokens: int,
    output_tokens: int,
    success: bool
):
    """Log classification performance metrics"""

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
        'operation_type': 'Classification',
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
