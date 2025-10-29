"""
API methods for manual AI triggers and operations
"""

import frappe
from helpdesk_ai.ai_engine.processor import ClaudeProcessor
from helpdesk_ai.ai_engine.rate_limiter import RateLimiter


@frappe.whitelist()
def analyze_ticket(ticket_id):
    """
    Manually trigger AI analysis for a ticket

    Args:
        ticket_id: HD Ticket ID

    Returns:
        dict with results
    """
    if not frappe.has_permission('HD Ticket', 'read', ticket_id):
        frappe.throw('Insufficient permissions')

    # Queue background job
    frappe.enqueue(
        'helpdesk_ai.ai_engine.processor.process_ticket_background',
        queue='default',
        timeout=300,
        ticket_id=ticket_id
    )

    return {
        'success': True,
        'message': f'AI analysis queued for ticket {ticket_id}'
    }


@frappe.whitelist()
def regenerate_responses(ticket_id):
    """
    Regenerate response suggestions for a ticket

    Args:
        ticket_id: HD Ticket ID

    Returns:
        dict with results
    """
    if not frappe.has_permission('HD Ticket', 'read', ticket_id):
        frappe.throw('Insufficient permissions')

    from helpdesk_ai.ai_engine.response_generator import generate_response_suggestions

    try:
        suggestion_id = generate_response_suggestions(ticket_id)

        return {
            'success': True,
            'suggestion_id': suggestion_id,
            'message': 'Response suggestions generated successfully'
        }

    except Exception as e:
        frappe.log_error(f"Response regeneration failed: {str(e)}", "API Error")
        return {
            'success': False,
            'error': str(e)
        }


@frappe.whitelist()
def get_analysis_for_ticket(ticket_id):
    """
    Get AI analysis results for a ticket

    Args:
        ticket_id: HD Ticket ID

    Returns:
        dict with analysis data
    """
    if not frappe.has_permission('HD Ticket', 'read', ticket_id):
        frappe.throw('Insufficient permissions')

    # Get latest analysis
    analyses = frappe.get_all(
        'AI Ticket Analysis',
        filters={'ticket': ticket_id},
        fields=['*'],
        order_by='analyzed_at desc',
        limit=1
    )

    if not analyses:
        return {
            'success': False,
            'message': 'No AI analysis found for this ticket'
        }

    analysis = analyses[0]

    # Get response suggestions
    suggestions = frappe.get_all(
        'AI Response Suggestion',
        filters={'ticket': ticket_id},
        fields=['*'],
        order_by='generated_at desc',
        limit=1
    )

    return {
        'success': True,
        'analysis': analysis,
        'suggestions': suggestions[0] if suggestions else None
    }


@frappe.whitelist()
def get_performance_stats(days=7):
    """
    Get AI performance statistics

    Args:
        days: Number of days to analyze (default: 7)

    Returns:
        dict with performance stats
    """
    if not frappe.has_permission('AI Performance Log', 'read'):
        frappe.throw('Insufficient permissions')

    start_date = frappe.utils.add_days(frappe.utils.today(), -int(days))

    # Get overall stats
    stats = frappe.db.sql("""
        SELECT
            COUNT(*) as total_operations,
            SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) as successful_operations,
            AVG(processing_time_ms) as avg_processing_time,
            SUM(total_cost) as total_cost,
            SUM(input_tokens) as total_input_tokens,
            SUM(output_tokens) as total_output_tokens
        FROM `tabAI Performance Log`
        WHERE DATE(timestamp) >= %s
    """, (start_date,), as_dict=True)[0]

    # Get stats by operation type
    by_operation = frappe.db.sql("""
        SELECT
            operation_type,
            COUNT(*) as count,
            AVG(processing_time_ms) as avg_time,
            SUM(total_cost) as cost
        FROM `tabAI Performance Log`
        WHERE DATE(timestamp) >= %s
        GROUP BY operation_type
    """, (start_date,), as_dict=True)

    # Get daily costs
    daily_costs = frappe.db.sql("""
        SELECT
            DATE(timestamp) as date,
            SUM(total_cost) as cost
        FROM `tabAI Performance Log`
        WHERE DATE(timestamp) >= %s
        GROUP BY DATE(timestamp)
        ORDER BY date
    """, (start_date,), as_dict=True)

    # Get current budget status
    settings = frappe.get_single('AI Settings')

    return {
        'success': True,
        'period_days': int(days),
        'overall': stats,
        'by_operation': by_operation,
        'daily_costs': daily_costs,
        'budget': {
            'monthly_budget': settings.monthly_budget,
            'current_month_cost': settings.current_month_cost,
            'percentage_used': (settings.current_month_cost / settings.monthly_budget * 100) if settings.monthly_budget else 0
        }
    }


@frappe.whitelist()
def get_rate_limit_status():
    """
    Get current rate limit status

    Returns:
        dict with rate limit info
    """
    settings = frappe.get_single('AI Settings')
    limiter = RateLimiter(settings.requests_per_minute)

    usage = limiter.get_current_usage()

    return {
        'success': True,
        'rate_limit': usage
    }


@frappe.whitelist()
def test_api_connection():
    """
    Test Claude API connection

    Returns:
        dict with connection test results
    """
    if not frappe.has_permission('AI Settings', 'read'):
        frappe.throw('Insufficient permissions')

    settings = frappe.get_single('AI Settings')

    if not settings.anthropic_api_key:
        return {
            'success': False,
            'error': 'API key not configured'
        }

    try:
        import anthropic

        client = anthropic.Anthropic(api_key=settings.get_password('anthropic_api_key'))

        # Make a simple test request
        response = client.messages.create(
            model="claude-3-5-haiku-20241022",
            max_tokens=50,
            messages=[{
                "role": "user",
                "content": "Reply with 'API connection successful' if you receive this message."
            }]
        )

        return {
            'success': True,
            'message': 'API connection successful',
            'model': "claude-3-5-haiku-20241022",
            'response': response.content[0].text
        }

    except Exception as e:
        frappe.log_error(f"API connection test failed: {str(e)}", "API Test Error")
        return {
            'success': False,
            'error': str(e)
        }


@frappe.whitelist()
def update_ticket_classification(ticket_id, category, subcategory=None):
    """
    Manually update ticket classification

    Args:
        ticket_id: HD Ticket ID
        category: Category name
        subcategory: Optional subcategory

    Returns:
        dict with results
    """
    if not frappe.has_permission('HD Ticket', 'write', ticket_id):
        frappe.throw('Insufficient permissions')

    ticket = frappe.get_doc('HD Ticket', ticket_id)

    ticket.db_set('ticket_type', category, update_modified=False)

    comment = f"Classification updated manually: {category}"
    if subcategory:
        comment += f" - {subcategory}"

    ticket.add_comment('Info', comment)
    frappe.db.commit()

    return {
        'success': True,
        'message': 'Classification updated successfully'
    }
