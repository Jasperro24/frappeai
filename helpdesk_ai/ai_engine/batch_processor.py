"""
Batch processing for unanalyzed tickets
"""

import frappe


def process_unanalyzed_tickets():
    """
    Process tickets that don't have AI analysis yet (called hourly by scheduler)

    This catches any tickets that may have been created when AI processing was
    disabled, or if there were errors during initial processing.
    """

    settings = frappe.get_single('AI Settings')

    if not settings.enable_ai_processing:
        return

    # Find tickets created in last 24 hours without AI analysis
    recent_date = frappe.utils.add_to_date(frappe.utils.now_datetime(), days=-1)

    tickets_without_analysis = frappe.db.sql("""
        SELECT t.name
        FROM `tabHD Ticket` t
        LEFT JOIN `tabAI Ticket Analysis` a ON a.ticket = t.name
        WHERE t.creation >= %s
        AND a.name IS NULL
        AND t.status != 'Closed'
        ORDER BY t.priority DESC, t.creation ASC
        LIMIT 20
    """, (recent_date,), as_dict=True)

    if not tickets_without_analysis:
        frappe.logger().info("No unanalyzed tickets found")
        return

    frappe.logger().info(f"Found {len(tickets_without_analysis)} unanalyzed tickets, queuing for processing")

    # Queue each ticket for processing
    for ticket in tickets_without_analysis:
        frappe.enqueue(
            'helpdesk_ai.ai_engine.processor.process_ticket_background',
            queue='default',
            timeout=300,
            ticket_id=ticket.name
        )

    frappe.db.commit()
