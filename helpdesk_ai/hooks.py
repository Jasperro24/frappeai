from . import __version__ as app_version

app_name = "helpdesk_ai"
app_title = "Helpdesk AI"
app_publisher = "Your Company"
app_description = "AI-powered automation for Frappe Helpdesk using Claude API"
app_email = "your.email@example.com"
app_license = "MIT"

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
# app_include_css = "/assets/helpdesk_ai/css/helpdesk_ai.css"
# app_include_js = "/assets/helpdesk_ai/js/helpdesk_ai.js"

# include js, css files in header of web template
# web_include_css = "/assets/helpdesk_ai/css/helpdesk_ai.css"
# web_include_js = "/assets/helpdesk_ai/js/helpdesk_ai.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "helpdesk_ai/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
# doctype_js = {"doctype" : "public/js/doctype.js"}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
#	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
# jinja = {
#	"methods": "helpdesk_ai.utils.jinja_methods",
#	"filters": "helpdesk_ai.utils.jinja_filters"
# }

# Installation
# ------------

# before_install = "helpdesk_ai.install.before_install"
# after_install = "helpdesk_ai.install.after_install"

# Uninstallation
# ------------

# before_uninstall = "helpdesk_ai.uninstall.before_uninstall"
# after_uninstall = "helpdesk_ai.uninstall.after_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "helpdesk_ai.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
#	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
#	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
#	"ToDo": "custom_app.overrides.CustomToDo"
# }

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
    "Communication": {
        "after_insert": "helpdesk_ai.ai_engine.email_processor.on_email_received"
    },
    "HD Ticket": {
        "after_insert": "helpdesk_ai.ai_engine.ticket_processor.on_ticket_created",
        "on_update": "helpdesk_ai.ai_engine.ticket_processor.on_ticket_updated"
    }
}

# Scheduled Tasks
# ---------------

scheduler_events = {
    "hourly": [
        "helpdesk_ai.ai_engine.batch_processor.process_unanalyzed_tickets"
    ],
    "daily": [
        "helpdesk_ai.ai_engine.monitoring.generate_daily_report",
        "helpdesk_ai.ai_engine.monitoring.check_budget_alerts"
    ],
    "cron": {
        "*/15 * * * *": [  # Every 15 minutes
            "helpdesk_ai.ai_engine.monitoring.check_urgent_unassigned_tickets"
        ]
    }
}

# Testing
# -------

# before_tests = "helpdesk_ai.install.before_tests"

# Overriding Methods
# ------------------------------
#
# override_whitelisted_methods = {
#	"frappe.desk.doctype.event.event.get_events": "helpdesk_ai.event.get_events"
# }
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
#	"Task": "helpdesk_ai.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]


# User Data Protection
# --------------------

# user_data_fields = [
#	{
#		"doctype": "{doctype_1}",
#		"filter_by": "{filter_by}",
#		"redact_fields": ["{field_1}", "{field_2}"],
#		"partial": 1,
#	},
#	{
#		"doctype": "{doctype_2}",
#		"filter_by": "{filter_by}",
#		"partial": 1,
#	},
#	{
#		"doctype": "{doctype_3}",
#		"strict": False,
#	},
#	{
#		"doctype": "{doctype_4}"
#	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
#	"helpdesk_ai.auth.validate"
# ]
