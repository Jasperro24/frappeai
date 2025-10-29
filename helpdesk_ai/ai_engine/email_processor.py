"""
Email processing hooks for AI integration
"""

import frappe


def on_email_received(doc, method=None):
    """
    Triggered when new email arrives (Communication DocType after_insert)

    Args:
        doc: Communication document
        method: Hook method name
    """
    # Only process received emails
    if doc.communication_type != "Communication" or doc.sent_or_received != "Received":
        return

    # Check if AI processing is enabled
    settings = frappe.get_single('AI Settings')
    if not settings.enable_ai_processing:
        return

    # Only process if linked to HD Ticket
    if doc.reference_doctype != 'HD Ticket':
        return

    ticket_id = doc.reference_name

    # Queue background job for AI processing
    frappe.enqueue(
        'helpdesk_ai.ai_engine.processor.process_ticket_background',
        queue='default',
        timeout=300,
        ticket_id=ticket_id,
        enqueue_after_commit=True  # Wait for transaction commit
    )

    frappe.logger().info(f"Queued AI processing for ticket {ticket_id} from email")
