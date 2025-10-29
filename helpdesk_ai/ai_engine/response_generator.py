"""
Response generation using Claude
"""

import frappe
import anthropic
import time
import re
from typing import Dict, Any, Optional, List


def generate_response_suggestions(ticket_id: str) -> Optional[str]:
    """
    Generate three response options for a ticket

    Args:
        ticket_id: HD Ticket ID

    Returns:
        str: Name of created AI Response Suggestion record
    """
    settings = frappe.get_single('AI Settings')

    if not settings.enable_response_generation:
        return None

    api_key = settings.get_password('anthropic_api_key')
    if not api_key:
        return None

    # Get ticket
    ticket = frappe.get_doc('HD Ticket', ticket_id)

    # Get ticket data
    ticket_data = {
        'subject': ticket.subject,
        'description': ticket.description,
        'ticket_type': ticket.ticket_type if hasattr(ticket, 'ticket_type') else 'Unknown',
        'priority': ticket.priority if hasattr(ticket, 'priority') else 'Medium',
        'customer': ticket.raised_by if hasattr(ticket, 'raised_by') else 'Unknown'
    }

    # Get conversation history
    conversation_history = get_conversation_history(ticket_id)

    # Get relevant knowledge base articles (placeholder for now)
    kb_articles = get_knowledge_base_articles(ticket_data['ticket_type'])

    # Generate responses
    client = anthropic.Anthropic(api_key=api_key)
    model = settings.response_generation_model or "claud-3-5-sonnet-20241022"

    prompt = build_response_generation_prompt(ticket_data, conversation_history, kb_articles)

    start_time = time.time()

    try:
        # Use prompt caching for knowledge base content
        system_prompts = [
            {
                "type": "text",
                "text": "You are an expert customer support agent known for clear, helpful, and empathetic communication."
            }
        ]

        # Add KB articles with caching if available
        if kb_articles:
            system_prompts.append({
                "type": "text",
                "text": f"<knowledge_base>{kb_articles}</knowledge_base>",
                "cache_control": {"type": "ephemeral"}
            })

        response = client.messages.create(
            model=model,
            max_tokens=4096,
            system=system_prompts,
            messages=[{"role": "user", "content": prompt}]
        )

        processing_time = int((time.time() - start_time) * 1000)

        response_text = response.content[0].text

        # Parse the three response options
        responses = parse_response_options(response_text)

        # Save to AI Response Suggestion
        suggestion_id = save_response_suggestions(
            ticket_id,
            responses,
            model,
            processing_time,
            kb_articles
        )

        # Log performance
        log_response_performance(
            ticket_id=ticket_id,
            model=model,
            processing_time_ms=processing_time,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            success=True
        )

        return suggestion_id

    except Exception as e:
        frappe.log_error(f"Response generation failed for {ticket_id}: {str(e)}", "Response Generation Error")
        return None


def build_response_generation_prompt(ticket_data: Dict, conversation_history: List, kb_articles: str) -> str:
    """Build response generation prompt"""

    # Format conversation history
    history_text = ""
    if conversation_history:
        history_text = "\n<conversation_history>\n"
        for msg in conversation_history:
            role = "Customer" if msg['from_customer'] else "Agent"
            history_text += f"[{role}]: {msg['content']}\n\n"
        history_text += "</conversation_history>\n"

    prompt = f"""<customer_context>
Ticket Type: {ticket_data['ticket_type']}
Priority: {ticket_data['priority']}
Customer: {ticket_data['customer']}
</customer_context>

<ticket_details>
Subject: {ticket_data['subject']}
Description: {ticket_data['description']}
</ticket_details>

{history_text}

Generate THREE different response options for the support agent:

1. QUICK RESPONSE (2-3 sentences)
   - Direct answer to the immediate question
   - Best for simple, straightforward issues
   - Maintains friendly but efficient tone
   - Include greeting and sign-off

2. STANDARD RESPONSE (1 paragraph)
   - Acknowledges customer concern with empathy
   - Provides clear step-by-step solution
   - Sets realistic expectations
   - Professional yet approachable tone
   - Include greeting and sign-off

3. COMPREHENSIVE RESPONSE (2-3 paragraphs)
   - Empathetic acknowledgment
   - Detailed explanation with examples
   - Multiple solution paths or alternatives
   - Links to resources and documentation
   - Proactive follow-up suggestions
   - Warm, consultative tone
   - Include greeting and sign-off

Format each response clearly with headers like:

## QUICK RESPONSE
[response text]

## STANDARD RESPONSE
[response text]

## COMPREHENSIVE RESPONSE
[response text]

Write in a professional customer service voice. Be helpful, empathetic, and solution-focused."""

    return prompt


def parse_response_options(response_text: str) -> Dict[str, str]:
    """
    Parse three response options from Claude's output

    Args:
        response_text: Claude's response

    Returns:
        dict with quick, standard, comprehensive responses
    """
    responses = {
        'quick': '',
        'standard': '',
        'comprehensive': ''
    }

    # Extract quick response
    quick_match = re.search(
        r'##?\s*QUICK RESPONSE\s*(.+?)(?=##?\s*STANDARD RESPONSE|$)',
        response_text,
        re.IGNORECASE | re.DOTALL
    )
    if quick_match:
        responses['quick'] = quick_match.group(1).strip()

    # Extract standard response
    standard_match = re.search(
        r'##?\s*STANDARD RESPONSE\s*(.+?)(?=##?\s*COMPREHENSIVE RESPONSE|$)',
        response_text,
        re.IGNORECASE | re.DOTALL
    )
    if standard_match:
        responses['standard'] = standard_match.group(1).strip()

    # Extract comprehensive response
    comprehensive_match = re.search(
        r'##?\s*COMPREHENSIVE RESPONSE\s*(.+?)$',
        response_text,
        re.IGNORECASE | re.DOTALL
    )
    if comprehensive_match:
        responses['comprehensive'] = comprehensive_match.group(1).strip()

    return responses


def get_conversation_history(ticket_id: str) -> List[Dict]:
    """Get conversation history for a ticket"""

    communications = frappe.get_all(
        'Communication',
        filters={
            'reference_doctype': 'HD Ticket',
            'reference_name': ticket_id
        },
        fields=['content', 'sender', 'sent_or_received', 'creation'],
        order_by='creation asc',
        limit=10  # Last 10 messages
    )

    history = []
    for comm in communications:
        history.append({
            'content': comm.content or '',
            'from_customer': comm.sent_or_received == 'Received',
            'timestamp': comm.creation
        })

    return history


def get_knowledge_base_articles(ticket_type: str) -> str:
    """
    Get relevant knowledge base articles (placeholder)

    In production, this would query your knowledge base
    """
    # Placeholder - implement actual KB lookup
    kb_articles = """
<article>
<title>General Support Guidelines</title>
<content>
Always greet customers warmly and thank them for contacting support.
Acknowledge their issue with empathy before providing solutions.
Provide step-by-step instructions when applicable.
Set clear expectations about resolution timelines.
Offer to follow up if the issue is not resolved.
</content>
</article>
"""

    return kb_articles


def save_response_suggestions(
    ticket_id: str,
    responses: Dict[str, str],
    model: str,
    processing_time_ms: int,
    kb_articles: str
) -> str:
    """
    Save AI response suggestions to DocType

    Returns:
        str: Name of created AI Response Suggestion record
    """
    suggestion = frappe.get_doc({
        'doctype': 'AI Response Suggestion',
        'ticket': ticket_id,
        'model_used': model,
        'quick_response': responses.get('quick', ''),
        'standard_response': responses.get('standard', ''),
        'comprehensive_response': responses.get('comprehensive', ''),
        'processing_time_ms': processing_time_ms,
        'knowledge_base_articles': kb_articles,
        'status': 'Pending'
    })

    suggestion.insert(ignore_permissions=True)
    frappe.db.commit()

    # Add comment to ticket
    ticket = frappe.get_doc('HD Ticket', ticket_id)
    ticket.add_comment(
        'Info',
        f'AI response suggestions generated. View suggestions: <a href="/app/ai-response-suggestion/{suggestion.name}">{suggestion.name}</a>'
    )

    return suggestion.name


def log_response_performance(
    ticket_id: str,
    model: str,
    processing_time_ms: int,
    input_tokens: int,
    output_tokens: int,
    success: bool
):
    """Log response generation performance metrics"""

    # Calculate costs
    pricing = {
        'claude-3-5-haiku-20241022': {'input': 1.00, 'output': 5.00},
        'claud-3-5-sonnet-20241022': {'input': 3.00, 'output': 15.00}
    }

    rates = pricing.get(model, pricing['claud-3-5-sonnet-20241022'])

    input_cost = (input_tokens / 1_000_000) * rates['input']
    output_cost = (output_tokens / 1_000_000) * rates['output']

    log_entry = frappe.get_doc({
        'doctype': 'AI Performance Log',
        'ticket': ticket_id,
        'operation_type': 'Response Generation',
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
