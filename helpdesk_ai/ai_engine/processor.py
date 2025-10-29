"""
Main Claude API processor with retry logic and error handling
"""

import frappe
import anthropic
import time
import random
import json
from functools import wraps
from typing import Dict, Any, Optional

class ClaudeProcessor:
    """Main processor for Claude AI integration"""

    def __init__(self):
        """Initialize Claude processor with settings"""
        self.settings = frappe.get_single('AI Settings')

        if not self.settings.enable_ai_processing:
            frappe.throw("AI Processing is disabled in AI Settings")

        api_key = self.settings.get_password('anthropic_api_key')
        if not api_key:
            frappe.throw("Anthropic API Key not configured in AI Settings")

        self.client = anthropic.Anthropic(api_key=api_key)
        self.default_model = self.settings.default_model or "claude-3-5-haiku-20241022"

    def process_ticket(self, ticket_id: str) -> Dict[str, Any]:
        """
        Complete ticket processing workflow

        Args:
            ticket_id: HD Ticket ID

        Returns:
            dict with processing results
        """
        try:
            start_time = time.time()

            # Get ticket document
            ticket = frappe.get_doc('HD Ticket', ticket_id)

            # Import modules
            from helpdesk_ai.ai_engine.classification import classify_ticket
            from helpdesk_ai.ai_engine.priority_analyzer import analyze_priority
            from helpdesk_ai.ai_engine.response_generator import generate_response_suggestions

            # Step 1: Extract structured information
            extracted_data = None
            if self.settings.enable_auto_categorization:
                extracted_data = self.extract_ticket_data(
                    ticket.description or '',
                    ticket.subject or ''
                )

            # Step 2: Classify and categorize
            classification = None
            if self.settings.enable_auto_categorization:
                classification = classify_ticket(
                    ticket.description or '',
                    ticket.subject or ''
                )

            # Step 3: Analyze priority and urgency
            priority_data = None
            if self.settings.enable_auto_priority:
                priority_data = analyze_priority(
                    ticket.description or '',
                    ticket.subject or '',
                    extracted_data
                )

            # Step 4: Update ticket with AI data
            if classification or priority_data:
                self.update_ticket_with_analysis(
                    ticket_id,
                    classification,
                    priority_data
                )

            # Step 5: Generate response suggestions
            suggestion_id = None
            if self.settings.enable_response_generation:
                suggestion_id = generate_response_suggestions(ticket_id)

            # Step 6: Store AI analysis
            analysis_id = self.save_ai_analysis(
                ticket_id,
                extracted_data,
                classification,
                priority_data,
                suggestion_id
            )

            processing_time = int((time.time() - start_time) * 1000)

            # Notify assigned agent
            if ticket.assigned_to:
                self.notify_agent(ticket, analysis_id)

            return {
                'success': True,
                'ticket_id': ticket_id,
                'analysis_id': analysis_id,
                'processing_time_ms': processing_time
            }

        except Exception as e:
            frappe.log_error(
                f"AI processing failed for ticket {ticket_id}: {str(e)}",
                "Claude Processing Error"
            )

            # Log performance with error
            self.log_performance(
                ticket_id=ticket_id,
                operation_type='Complete Processing',
                model_used=self.default_model,
                processing_time_ms=0,
                success=False,
                error_message=str(e)
            )

            return {
                'success': False,
                'ticket_id': ticket_id,
                'error': str(e)
            }

    @retry_with_exponential_backoff(max_retries=3)
    def extract_ticket_data(self, content: str, subject: str) -> Dict[str, Any]:
        """
        Extract structured data using Claude tool calling

        Args:
            content: Ticket description
            subject: Ticket subject

        Returns:
            dict with extracted data
        """
        start_time = time.time()

        tools = [{
            "name": "extract_ticket_info",
            "description": "Extract customer and issue information from support ticket",
            "input_schema": {
                "type": "object",
                "properties": {
                    "customer_email": {
                        "type": "string",
                        "description": "Customer email address"
                    },
                    "customer_name": {
                        "type": "string",
                        "description": "Customer full name"
                    },
                    "issue_summary": {
                        "type": "string",
                        "description": "Clear, concise summary of the issue (50-100 chars)"
                    },
                    "issue_details": {
                        "type": "string",
                        "description": "Detailed description of the problem"
                    },
                    "products_mentioned": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of products or services mentioned"
                    },
                    "error_messages": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Any error codes or messages mentioned"
                    },
                    "urgency_indicators": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Phrases indicating urgency or time sensitivity"
                    }
                },
                "required": ["issue_summary"]
            }
        }]

        try:
            response = self.client.messages.create(
                model=self.default_model,
                max_tokens=2048,
                tools=tools,
                tool_choice={"type": "tool", "name": "extract_ticket_info"},
                messages=[{
                    "role": "user",
                    "content": f"""Extract all relevant information from this support ticket.

<ticket>
Subject: {subject}
Content: {content}
</ticket>

Extract customer details, issue information, urgency indicators, and any other relevant data."""
                }]
            )

            processing_time = int((time.time() - start_time) * 1000)

            # Extract tool input
            tool_input = response.content[0].input if response.content else {}

            # Log performance
            self.log_performance(
                operation_type='Information Extraction',
                model_used=self.default_model,
                processing_time_ms=processing_time,
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
                success=True
            )

            return tool_input

        except Exception as e:
            frappe.log_error(f"Extraction failed: {str(e)}", "Claude Extraction Error")
            raise

    def update_ticket_with_analysis(
        self,
        ticket_id: str,
        classification: Optional[Dict],
        priority_data: Optional[Dict]
    ):
        """
        Update ticket with AI analysis results

        Args:
            ticket_id: HD Ticket ID
            classification: Classification results
            priority_data: Priority analysis results
        """
        ticket = frappe.get_doc('HD Ticket', ticket_id)

        # Update classification if available
        if classification:
            if classification.get('category'):
                # Check if ticket_type field exists and category is valid
                ticket.db_set('ticket_type', classification['category'], update_modified=False)

            # Add classification comment
            comment_text = f"""AI Classification:
- Category: {classification.get('category', 'N/A')}
- Subcategory: {classification.get('subcategory', 'N/A')}
- Confidence: {classification.get('confidence', 0)}%"""

            if classification.get('reasoning'):
                comment_text += f"\n- Reasoning: {classification['reasoning']}"

            ticket.add_comment('Info', comment_text)

        # Update priority if available
        if priority_data:
            if priority_data.get('priority'):
                ticket.db_set('priority', priority_data['priority'], update_modified=False)

            # Add priority comment
            comment_text = f"""AI Priority Analysis:
- Priority: {priority_data.get('priority', 'N/A')}
- Urgency Score: {priority_data.get('urgency_score', 0)}/10
- Sentiment: {priority_data.get('sentiment', 'N/A')}"""

            if priority_data.get('key_indicators'):
                comment_text += f"\n- Key Indicators: {priority_data['key_indicators']}"

            if priority_data.get('business_impact'):
                comment_text += f"\n- Business Impact: {priority_data['business_impact']}"

            ticket.add_comment('Info', comment_text)

        frappe.db.commit()

    def save_ai_analysis(
        self,
        ticket_id: str,
        extracted_data: Optional[Dict],
        classification: Optional[Dict],
        priority_data: Optional[Dict],
        suggestions: Optional[Dict]
    ) -> str:
        """
        Save AI analysis to AI Ticket Analysis DocType

        Returns:
            analysis_id: Name of created AI Ticket Analysis record
        """
        analysis = frappe.get_doc({
            'doctype': 'AI Ticket Analysis',
            'ticket': ticket_id,
            'model_used': self.default_model,
            'predicted_category': classification.get('category') if classification else None,
            'predicted_subcategory': classification.get('subcategory') if classification else None,
            'classification_confidence': classification.get('confidence') if classification else None,
            'classification_reasoning': classification.get('reasoning') if classification else None,
            'predicted_priority': priority_data.get('priority') if priority_data else None,
            'urgency_score': priority_data.get('urgency_score') if priority_data else None,
            'sentiment': priority_data.get('sentiment') if priority_data else None,
            'priority_reasoning': priority_data.get('reasoning') if priority_data else None,
            'key_indicators': priority_data.get('key_indicators') if priority_data else None,
            'business_impact': priority_data.get('business_impact') if priority_data else None,
            'extracted_customer_info': json.dumps(extracted_data) if extracted_data else None
        })

        analysis.insert(ignore_permissions=True)
        frappe.db.commit()

        return analysis.name

    def notify_agent(self, ticket: Any, analysis_id: str):
        """Send real-time notification to assigned agent"""
        frappe.publish_realtime(
            'ai_analysis_complete',
            {
                'ticket_id': ticket.name,
                'ticket_subject': ticket.subject,
                'analysis_id': analysis_id
            },
            user=ticket.assigned_to
        )

    def log_performance(
        self,
        ticket_id: Optional[str] = None,
        operation_type: str = 'Unknown',
        model_used: str = '',
        processing_time_ms: int = 0,
        input_tokens: int = 0,
        output_tokens: int = 0,
        cached_tokens: int = 0,
        success: bool = True,
        error_message: str = ''
    ):
        """Log API performance metrics"""
        # Calculate costs based on model pricing
        input_cost, output_cost, cache_cost = self.calculate_costs(
            model_used,
            input_tokens,
            output_tokens,
            cached_tokens
        )

        log_entry = frappe.get_doc({
            'doctype': 'AI Performance Log',
            'ticket': ticket_id,
            'operation_type': operation_type,
            'model_used': model_used,
            'processing_time_ms': processing_time_ms,
            'input_tokens': input_tokens,
            'output_tokens': output_tokens,
            'cached_tokens': cached_tokens,
            'input_cost': input_cost,
            'output_cost': output_cost,
            'cache_cost': cache_cost,
            'success': success,
            'error_message': error_message if not success else None
        })

        log_entry.insert(ignore_permissions=True)
        frappe.db.commit()

    def calculate_costs(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
        cached_tokens: int
    ) -> tuple:
        """
        Calculate API costs based on token usage

        Returns:
            tuple of (input_cost, output_cost, cache_cost)
        """
        # Pricing as of January 2025 (per million tokens)
        pricing = {
            'claude-3-5-haiku-20241022': {'input': 1.00, 'output': 5.00, 'cache': 0.10},
            'claud-3-5-sonnet-20241022': {'input': 3.00, 'output': 15.00, 'cache': 0.30},
            'claude-3-opus-20240229': {'input': 15.00, 'output': 75.00, 'cache': 1.50}
        }

        rates = pricing.get(model, pricing['claude-3-5-haiku-20241022'])

        input_cost = (input_tokens / 1_000_000) * rates['input']
        output_cost = (output_tokens / 1_000_000) * rates['output']
        cache_cost = (cached_tokens / 1_000_000) * rates['cache']

        return input_cost, output_cost, cache_cost


@frappe.whitelist()
def process_ticket_background(ticket_id: str):
    """
    Background job entry point for ticket processing

    Args:
        ticket_id: HD Ticket ID
    """
    try:
        processor = ClaudeProcessor()
        result = processor.process_ticket(ticket_id)
        frappe.logger().info(f"AI processing completed for ticket {ticket_id}: {result}")
        return result
    except Exception as e:
        frappe.log_error(f"Background processing failed for {ticket_id}: {str(e)}", "AI Background Job Error")
        return {'success': False, 'error': str(e)}


def retry_with_exponential_backoff(max_retries=3, base_delay=1):
    """
    Decorator for retrying failed API calls with exponential backoff

    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Base delay in seconds (doubles with each retry)
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)

                except anthropic.RateLimitError as e:
                    if attempt == max_retries:
                        frappe.log_error(f"Rate limit exceeded after {max_retries} retries", "Claude Rate Limit")
                        raise

                    delay = base_delay * (2 ** attempt) + random.uniform(0, 1)
                    frappe.log_error(
                        f"Rate limit hit on attempt {attempt + 1}, retrying in {delay:.1f}s",
                        "Claude Retry"
                    )
                    time.sleep(delay)

                except anthropic.APIError as e:
                    frappe.log_error(f"Claude API error: {str(e)}", "Claude API Error")
                    raise

                except Exception as e:
                    frappe.log_error(f"Unexpected error: {str(e)}", "Claude Processing Error")
                    raise

        return wrapper
    return decorator
