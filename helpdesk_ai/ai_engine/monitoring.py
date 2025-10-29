"""
Monitoring and reporting for AI system
"""

import frappe
from datetime import datetime, timedelta


def generate_daily_report():
    """Generate daily AI performance report (called by scheduler)"""

    yesterday = frappe.utils.add_days(frappe.utils.today(), -1)

    # Get performance metrics
    metrics = frappe.db.sql("""
        SELECT
            operation_type,
            COUNT(*) as total_operations,
            SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) as successful,
            AVG(processing_time_ms) as avg_processing_time,
            SUM(input_tokens) as total_input_tokens,
            SUM(output_tokens) as total_output_tokens,
            SUM(total_cost) as total_cost
        FROM `tabAI Performance Log`
        WHERE DATE(timestamp) = %s
        GROUP BY operation_type
    """, (yesterday,), as_dict=True)

    if not metrics:
        frappe.logger().info("No AI operations performed yesterday")
        return

    # Calculate totals
    total_ops = sum(m['total_operations'] for m in metrics)
    total_cost = sum(m['total_cost'] or 0 for m in metrics)
    success_rate = sum(m['successful'] for m in metrics) / total_ops * 100 if total_ops > 0 else 0

    # Build report
    report = f"""
    <h2>AI System Daily Report - {yesterday}</h2>

    <h3>Summary</h3>
    <ul>
        <li>Total Operations: {total_ops}</li>
        <li>Success Rate: {success_rate:.1f}%</li>
        <li>Total Cost: ${total_cost:.4f}</li>
    </ul>

    <h3>Operations Breakdown</h3>
    <table border="1" cellpadding="5">
        <tr>
            <th>Operation Type</th>
            <th>Count</th>
            <th>Success Rate</th>
            <th>Avg Time (ms)</th>
            <th>Cost</th>
        </tr>
    """

    for m in metrics:
        success_pct = (m['successful'] / m['total_operations'] * 100) if m['total_operations'] > 0 else 0
        report += f"""
        <tr>
            <td>{m['operation_type']}</td>
            <td>{m['total_operations']}</td>
            <td>{success_pct:.1f}%</td>
            <td>{m['avg_processing_time']:.0f}</td>
            <td>${m['total_cost']:.4f}</td>
        </tr>
        """

    report += "</table>"

    # Send email to system managers
    recipients = get_system_manager_emails()

    if recipients:
        frappe.sendmail(
            recipients=recipients,
            subject=f'AI System Daily Report - {yesterday}',
            message=report
        )

    frappe.logger().info(f"Daily AI report generated for {yesterday}")


def check_budget_alerts():
    """Check budget and send alerts if thresholds exceeded (called by scheduler)"""

    settings = frappe.get_single('AI Settings')

    if not settings.monthly_budget:
        return

    current_cost = settings.current_month_cost or 0
    budget = settings.monthly_budget
    threshold = settings.budget_alert_threshold or 90

    threshold_amount = budget * (threshold / 100)

    if current_cost >= threshold_amount:
        percentage = (current_cost / budget * 100)

        # Send alert
        recipients = get_system_manager_emails()

        if recipients:
            frappe.sendmail(
                recipients=recipients,
                subject=f'AI Budget Alert - {percentage:.1f}% Used',
                message=f"""
                    <p>The AI processing budget has exceeded {threshold}% of the monthly limit.</p>
                    <p><strong>Current Cost:</strong> ${current_cost:.2f}</p>
                    <p><strong>Monthly Budget:</strong> ${budget:.2f}</p>
                    <p><strong>Percentage Used:</strong> {percentage:.1f}%</p>
                    <p>Please review AI Settings to adjust budget or usage.</p>
                """
            )

        frappe.logger().warning(f"Budget alert: ${current_cost:.2f} / ${budget:.2f} ({percentage:.1f}%)")


def check_urgent_unassigned_tickets():
    """Check for urgent tickets that haven't been assigned (called every 15 min)"""

    # Get high/critical priority tickets that are unassigned
    urgent_tickets = frappe.get_all(
        'HD Ticket',
        filters={
            'status': ['in', ['Open', 'Replied']],
            'priority': ['in', ['High', 'Critical']],
            'assigned_to': ['is', 'not set']
        },
        fields=['name', 'subject', 'priority', 'creation'],
        order_by='creation asc'
    )

    if not urgent_tickets:
        return

    # Check if any have been open for more than 30 minutes
    thirty_mins_ago = frappe.utils.add_to_date(frappe.utils.now_datetime(), minutes=-30)

    overdue_tickets = [
        t for t in urgent_tickets
        if t.creation < thirty_mins_ago
    ]

    if overdue_tickets:
        # Send alert
        recipients = get_system_manager_emails()

        message = "<h3>Urgent Unassigned Tickets</h3><ul>"
        for ticket in overdue_tickets:
            age_minutes = (frappe.utils.now_datetime() - ticket.creation).total_seconds() / 60
            message += f"<li><a href='/app/hd-ticket/{ticket.name}'>{ticket.name}</a> - {ticket.subject} ({ticket.priority}) - Open for {age_minutes:.0f} minutes</li>"
        message += "</ul>"

        if recipients:
            frappe.sendmail(
                recipients=recipients,
                subject=f'{len(overdue_tickets)} Urgent Tickets Unassigned',
                message=message
            )

        frappe.logger().warning(f"{len(overdue_tickets)} urgent tickets unassigned for >30 minutes")


def get_system_manager_emails():
    """Get email addresses of all system managers"""

    users = frappe.get_all(
        'Has Role',
        filters={'role': 'System Manager', 'parenttype': 'User'},
        fields=['parent']
    )

    emails = []
    for user in users:
        user_email = frappe.db.get_value('User', user.parent, 'email')
        if user_email:
            emails.append(user_email)

    return emails


def reset_monthly_budget():
    """Reset monthly cost counter (should be called on 1st of each month)"""

    settings = frappe.get_single('AI Settings')
    settings.reset_monthly_cost()

    frappe.logger().info("Monthly AI budget counter reset")
