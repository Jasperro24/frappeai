# Copyright (c) 2025, Your Company and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

class AISettings(Document):
    def validate(self):
        """Validate settings"""
        if self.enable_ai_processing and not self.anthropic_api_key:
            frappe.throw("Anthropic API Key is required when AI Processing is enabled")

        if self.budget_alert_threshold and (self.budget_alert_threshold < 0 or self.budget_alert_threshold > 100):
            frappe.throw("Budget alert threshold must be between 0 and 100")

    def get_api_key(self):
        """Get decrypted API key"""
        return self.get_password('anthropic_api_key')

    def update_monthly_cost(self, cost):
        """Update current month cost"""
        current_cost = self.current_month_cost or 0
        new_cost = current_cost + cost

        self.db_set('current_month_cost', new_cost, update_modified=False)

        # Check budget alert
        if self.monthly_budget and self.budget_alert_threshold:
            threshold_amount = self.monthly_budget * (self.budget_alert_threshold / 100)
            if new_cost >= threshold_amount:
                self.send_budget_alert(new_cost)

    def send_budget_alert(self, current_cost):
        """Send budget alert to system managers"""
        frappe.publish_realtime(
            'ai_budget_alert',
            {
                'current_cost': current_cost,
                'monthly_budget': self.monthly_budget,
                'percentage': (current_cost / self.monthly_budget * 100) if self.monthly_budget else 0
            },
            user='Administrator'
        )

        # Send email notification
        recipients = frappe.get_all(
            'Has Role',
            filters={'role': 'System Manager', 'parenttype': 'User'},
            fields=['parent']
        )

        if recipients:
            frappe.sendmail(
                recipients=[r.parent for r in recipients],
                subject='AI Budget Alert - Threshold Exceeded',
                message=f"""
                    <p>The AI processing budget has exceeded {self.budget_alert_threshold}% of the monthly limit.</p>
                    <p><strong>Current Cost:</strong> ${current_cost:.2f}</p>
                    <p><strong>Monthly Budget:</strong> ${self.monthly_budget:.2f}</p>
                    <p><strong>Percentage Used:</strong> {(current_cost / self.monthly_budget * 100):.1f}%</p>
                    <p>Please review AI Settings to adjust budget or usage.</p>
                """
            )

    def reset_monthly_cost(self):
        """Reset monthly cost counter (called by scheduler)"""
        self.db_set('current_month_cost', 0, update_modified=False)
        self.db_set('last_reset_date', frappe.utils.today(), update_modified=False)
