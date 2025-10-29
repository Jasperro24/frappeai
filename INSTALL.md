## Installation Guide

Complete step-by-step instructions for installing and configuring the Helpdesk AI app.

## Prerequisites

1. **Frappe Framework** (version 14 or higher)
2. **Frappe Helpdesk** app installed
3. **Anthropic API Key** (sign up at https://console.anthropic.com)
4. **Redis** (for background job queuing)
5. **Python 3.10+**

## Installation Steps

### 1. Install the App

```bash
cd frappe-bench

# Get the app from local directory
bench get-app /path/to/helpdesk_ai

# Or if installing from git repository
bench get-app https://github.com/yourusername/helpdesk_ai.git

# Install on your site
bench --site your-site.local install-app helpdesk_ai
```

### 2. Verify Installation

```bash
# Check if app is installed
bench --site your-site.local list-apps

# You should see 'helpdesk_ai' in the list
```

### 3. Install Python Dependencies

The app requires the `anthropic` Python SDK:

```bash
cd frappe-bench/apps/helpdesk_ai
pip install -r requirements.txt
```

### 4. Restart Services

```bash
bench restart

# Or if using supervisor
sudo supervisorctl restart all
```

## Configuration

### 1. Configure AI Settings

Navigate to **Setup > AI Settings** in your Frappe desk.

#### API Configuration

- **Anthropic API Key**: Enter your API key from Anthropic Console
  - The key is stored encrypted in the database
  - Format: `sk-ant-...`

- **Default Model**: Choose the default model
  - `claude-3-5-haiku-20241022` (recommended for cost efficiency)
  - `claud-3-5-sonnet-20241022` (better quality, higher cost)

- **Fallback Model**: Model to use if primary fails
  - Usually set to `claude-3-5-haiku-20241022`

#### Feature Toggles

Enable/disable AI features:

- **Enable AI Processing**: Master toggle for all AI features
- **Enable Auto Categorization**: Automatic ticket classification
- **Enable Auto Priority**: Automatic priority assignment
- **Enable Response Generation**: Generate response suggestions

#### Model Selection by Task

Fine-tune which model to use for each operation:

- **Classification Model**: For ticket categorization (use Haiku)
- **Priority Analysis Model**: For urgency analysis (use Haiku)
- **Response Generation Model**: For response drafts (use Sonnet for quality)

#### Cost and Budget

Set spending limits:

- **Monthly Budget (USD)**: Maximum monthly spend (e.g., 100.00)
- **Budget Alert Threshold**: Percentage at which to alert (e.g., 90%)
- **Current Month Cost**: Shows actual spend (auto-calculated)
- **Last Reset Date**: When budget was last reset

#### Rate Limiting

Control API usage:

- **Requests Per Minute**: Max API calls per minute (default: 50)
- **Max Retries**: Retry attempts for failed calls (default: 3)
- **Retry Base Delay**: Initial retry delay in seconds (default: 1)
- **Timeout**: Request timeout in seconds (default: 300)

### 2. Configure Email Accounts

For automatic email processing:

1. Go to **Setup > Email Account**
2. Configure your support email account with IMAP
3. Enable **Enable Incoming**
4. Set **Append To** to appropriate DocType (Communication or HD Ticket)

The app will automatically process incoming emails and create tickets with AI analysis.

### 3. Start Background Workers

Background workers are essential for AI processing:

```bash
# Start default worker
bench worker --queue default

# Or configure in common_site_config.json
{
    "background_workers": 1,
    "auto_start_scheduler": true
}

# Then start with supervisor
bench setup supervisor
sudo supervisorctl reread
sudo supervisorctl update
```

### 4. Configure Scheduled Tasks

The app includes several scheduled tasks (configured in hooks.py):

- **Hourly**: Process unanalyzed tickets
- **Daily**: Generate performance reports, check budget alerts
- **Every 15 minutes**: Check urgent unassigned tickets

These run automatically if the scheduler is enabled.

## Verification

### 1. Test API Connection

```bash
# Via bench console
bench --site your-site.local console

>>> import frappe
>>> frappe.call('helpdesk_ai.api.test_api_connection')
```

Or use the test button in AI Settings.

### 2. Test Ticket Analysis

Create a test ticket:

```bash
# Via API
POST /api/method/helpdesk_ai.api.analyze_ticket
{
    "ticket_id": "HD-TICKET-00001"
}
```

Or manually trigger from ticket view.

### 3. Check Background Jobs

```bash
# View Redis queue
bench --site your-site.local redis-queue status

# Check error logs
bench --site your-site.local console

>>> frappe.get_all('Error Log', limit=5)
```

## Usage

### Automatic Processing

Once configured, tickets are automatically processed:

1. Email arrives → Communication created
2. `after_insert` hook triggers
3. Background job queued
4. Claude API called for analysis
5. Ticket updated with:
   - Category and subcategory
   - Priority level
   - Sentiment score
   - Response suggestions

### Manual Triggers

#### From Desk UI

On any HD Ticket, use custom buttons:
- "Analyze with AI" - Trigger analysis
- "Regenerate Responses" - Generate new suggestions
- "View AI Analysis" - See analysis details

#### Via API

```python
# Analyze ticket
frappe.call('helpdesk_ai.api.analyze_ticket', ticket_id='HD-TICKET-00001')

# Regenerate responses
frappe.call('helpdesk_ai.api.regenerate_responses', ticket_id='HD-TICKET-00001')

# Get analysis
frappe.call('helpdesk_ai.api.get_analysis_for_ticket', ticket_id='HD-TICKET-00001')

# Get performance stats
frappe.call('helpdesk_ai.api.get_performance_stats', days=7)
```

### Viewing Results

#### AI Ticket Analysis

Go to **Helpdesk AI Integration > AI Ticket Analysis** to view:
- Classification results with confidence scores
- Priority analysis with reasoning
- Extracted data and key indicators
- Sentiment analysis

#### AI Response Suggestion

Go to **Helpdesk AI Integration > AI Response Suggestion** to view:
- Quick response (2-3 sentences)
- Standard response (1 paragraph)
- Comprehensive response (2-3 paragraphs)

Agents can copy these suggestions into their replies.

#### AI Performance Log

Go to **Helpdesk AI Integration > AI Performance Log** to track:
- Processing times
- Token usage
- Costs per operation
- Success/error rates

## Monitoring

### Budget Monitoring

- Check **AI Settings** for current month cost
- Alerts sent at 90% budget usage (configurable)
- Daily email reports to System Managers

### Performance Monitoring

View performance dashboard:
- Success rates by operation type
- Average processing times
- Daily cost trends
- Token usage patterns

### Error Monitoring

Check **Error Log** DocType for:
- API connection errors
- Rate limit hits
- Processing failures
- Invalid configurations

## Troubleshooting

### Issue: Background jobs not processing

**Solutions:**
```bash
# Check if workers are running
ps aux | grep bench

# Start worker manually
bench worker --queue default

# Check supervisor status
sudo supervisorctl status all

# Restart workers
sudo supervisorctl restart all
```

### Issue: API key errors

**Solutions:**
1. Verify API key in AI Settings
2. Check key format: `sk-ant-api03-...`
3. Verify key permissions in Anthropic Console
4. Test connection using `test_api_connection` method

### Issue: Rate limit exceeded

**Solutions:**
1. Increase **Requests Per Minute** in AI Settings
2. Reduce ticket processing frequency
3. Disable features temporarily (categorization, responses)
4. Upgrade Anthropic plan for higher limits

### Issue: High costs

**Solutions:**
1. Use Haiku model for classification and priority analysis
2. Disable response generation if not needed
3. Reduce batch processing frequency
4. Set lower monthly budget to hard stop
5. Review performance logs to identify expensive operations

### Issue: Tickets not being analyzed

**Solutions:**
1. Check AI Settings: Ensure **Enable AI Processing** is checked
2. Verify Email Account configuration
3. Check Error Logs for processing failures
4. Manually trigger analysis via API
5. Run batch processor: `helpdesk_ai.ai_engine.batch_processor.process_unanalyzed_tickets`

### Issue: Low classification accuracy

**Solutions:**
1. Review AI Ticket Analysis records for patterns
2. Adjust category definitions in `classification.py`
3. Add more few-shot examples in prompts
4. Switch to Sonnet model for better accuracy
5. Provide feedback and corrections to improve over time

## Maintenance

### Daily Tasks

- Review error logs
- Check budget usage
- Monitor performance metrics
- Review urgent unassigned tickets

### Weekly Tasks

- Analyze classification accuracy
- Review agent feedback on suggestions
- Adjust category definitions if needed
- Optimize prompts based on results

### Monthly Tasks

- Budget review and planning
- Performance optimization
- Model selection review
- Cost analysis by operation type

## Uninstallation

If you need to remove the app:

```bash
# Uninstall from site
bench --site your-site.local uninstall-app helpdesk_ai

# Remove app files
cd frappe-bench/apps
rm -rf helpdesk_ai

# Remove from apps.txt
nano sites/your-site.local/apps.txt
# Remove 'helpdesk_ai' line
```

Note: Uninstalling will remove all AI analysis data and settings.

## Support

For issues and questions:

1. Check Error Logs in Frappe
2. Review this documentation
3. Check Frappe Forum: https://discuss.frappe.io
4. File issues on GitHub repository

## Security Considerations

1. **API Key Protection**
   - API keys are stored encrypted
   - Only System Managers can view/edit
   - Rotate keys quarterly

2. **Data Privacy**
   - Ticket content is sent to Anthropic API
   - Review Anthropic's privacy policy
   - Consider data residency requirements

3. **Access Control**
   - AI Settings: System Manager only
   - AI Analysis: Support Team + System Manager
   - Performance Logs: Support Team (read-only)

4. **Rate Limiting**
   - Prevents API abuse
   - Protects from unexpected costs
   - Configurable per environment

## Best Practices

1. **Start Small**
   - Enable one feature at a time
   - Test with low-volume tickets first
   - Monitor costs closely initially

2. **Model Selection**
   - Use Haiku for classification and priority
   - Use Sonnet only for response generation
   - Consider Opus only for critical/complex cases

3. **Budget Management**
   - Set conservative budgets initially
   - Enable 90% alerts
   - Review daily reports
   - Adjust based on value delivered

4. **Quality Monitoring**
   - Review AI classifications regularly
   - Collect agent feedback
   - Track correction rates
   - Iterate on prompts

5. **Performance Optimization**
   - Use prompt caching for KB articles
   - Batch process during off-hours
   - Adjust processing frequency based on volume
   - Disable features if not providing value

## Advanced Configuration

### Custom Categories

Edit `helpdesk_ai/ai_engine/classification.py`:

```python
TICKET_CATEGORIES = {
    "Your Custom Category": [
        "Subcategory 1",
        "Subcategory 2"
    ],
    # ... more categories
}
```

### Custom Prompts

Modify prompt templates in:
- `classification.py` - Classification prompts
- `priority_analyzer.py` - Priority prompts
- `response_generator.py` - Response generation prompts

### Knowledge Base Integration

Implement KB lookup in `response_generator.py`:

```python
def get_knowledge_base_articles(ticket_type: str) -> str:
    # Your KB integration here
    articles = frappe.get_all('Knowledge Base Article', ...)
    return format_articles(articles)
```

### Custom Routing Rules

Edit routing matrix in `classification.py`:

```python
routing_rules = {
    ("Your Category", "high"): "Your Team Name",
    # ... more rules
}
```

## Updates

To update the app:

```bash
cd frappe-bench/apps/helpdesk_ai
git pull

# If database schema changed
bench --site your-site.local migrate

# Restart
bench restart
```

## License

MIT License - See LICENSE file for details.

## Credits

Built with:
- Frappe Framework
- Claude API by Anthropic
- Frappe Helpdesk
