"""
Ticket processing hooks for AI integration
"""

import frappe


def on_ticket_created(doc, method=None):
    """
    Triggered when new HD Ticket is created (after_insert)

    Args:
        doc: HD Ticket document
        method: Hook method name
    """
    # Check if AI processing is enabled
    settings = frappe.get_single('AI Settings')
    if not settings.enable_ai_processing:
        return

    # Queue background job for AI processing
    frappe.enqueue(
        'helpdesk_ai.ai_engine.processor.process_ticket_background',
        queue='default',
        timeout=300,
        ticket_id=doc.name,
        enqueue_after_commit=True  # Wait for transaction commit
    )

    frappe.logger().info(f"Queued AI processing for new ticket {doc.name}")


def on_ticket_updated(doc, method=None):
    """
    Triggered when HD Ticket is updated (on_update)

    Args:
        doc: HD Ticket document
        method: Hook method name
    """
    # Check if AI processing is enabled
    settings = frappe.get_single('AI Settings')
    if not settings.enable_ai_processing:
        return

    # Check if this is a significant update that warrants re-analysis
    # For example, if new description is added or priority changed manually
    if doc.has_value_changed('description') or doc.has_value_changed('subject'):
        # Only re-analyze if the change is significant (more than just a typo fix)
        old_desc = doc.get_doc_before_save().description if doc.get_doc_before_save() else ''
        new_desc = doc.description or ''

        # Simple heuristic: re-analyze if description changed by >20% or >100 chars
        if old_desc and new_desc:
            diff_length = abs(len(new_desc) - len(old_desc))
            if diff_length > 100 or (diff_length / max(len(old_desc), 1) > 0.2):
                frappe.enqueue(
                    'helpdesk_ai.ai_engine.processor.process_ticket_background',
                    queue='default',
                    timeout=300,
                    ticket_id=doc.name,
                    enqueue_after_commit=True
                )
                frappe.logger().info(f"Queued AI re-processing for updated ticket {doc.name}")
