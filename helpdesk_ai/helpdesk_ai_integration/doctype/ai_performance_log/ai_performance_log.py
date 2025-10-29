# Copyright (c) 2025, Your Company and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

class AIPerformanceLog(Document):
    def before_insert(self):
        """Calculate total cost before inserting"""
        self.total_cost = (self.input_cost or 0) + (self.output_cost or 0) + (self.cache_cost or 0)

        # Update monthly cost in settings
        if self.total_cost > 0:
            settings = frappe.get_single('AI Settings')
            settings.update_monthly_cost(self.total_cost)
