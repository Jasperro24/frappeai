"""
Rate limiting for Claude API calls
"""

import frappe
import time


class RateLimiter:
    """Rate limiter for API calls"""

    def __init__(self, requests_per_minute=50):
        """
        Initialize rate limiter

        Args:
            requests_per_minute: Maximum requests allowed per minute
        """
        self.rpm_limit = requests_per_minute

    def check_and_wait(self):
        """
        Check rate limit and wait if necessary

        Raises:
            Exception if rate limit is consistently exceeded
        """
        cache = frappe.cache()
        current_minute = frappe.utils.now_datetime().strftime('%Y-%m-%d %H:%M')
        key = f"claude_rate_limit:{current_minute}"

        current_requests = int(cache.get(key) or 0)

        if current_requests >= self.rpm_limit:
            frappe.logger().warning(f"Rate limit reached ({current_requests}/{self.rpm_limit}). Waiting...")
            time.sleep(60)  # Wait for next minute

            # Check again after waiting
            new_minute = frappe.utils.now_datetime().strftime('%Y-%m-%d %H:%M')
            if new_minute == current_minute:
                # Still in same minute, throw error
                frappe.throw(f"Rate limit exceeded: {current_requests}/{self.rpm_limit} requests per minute")

            # Update key for new minute
            key = f"claude_rate_limit:{new_minute}"
            current_requests = int(cache.get(key) or 0)

        # Increment counter
        cache.setex(key, 60, current_requests + 1)

    def get_current_usage(self) -> dict:
        """
        Get current rate limit usage

        Returns:
            dict with current usage stats
        """
        cache = frappe.cache()
        current_minute = frappe.utils.now_datetime().strftime('%Y-%m-%d %H:%M')
        key = f"claude_rate_limit:{current_minute}"

        current_requests = int(cache.get(key) or 0)

        return {
            'current_minute': current_minute,
            'requests_this_minute': current_requests,
            'limit': self.rpm_limit,
            'percentage': (current_requests / self.rpm_limit * 100) if self.rpm_limit > 0 else 0
        }
