# Helpdesk AI

AI-powered automation for Frappe Helpdesk using Claude API. This app provides intelligent ticket generation, automated categorization, priority assignment, and response suggestions.

## Features

1. **Email Integration with AI Processing**
   - Automatic processing of incoming emails
   - Background job execution to avoid blocking
   - Integration with Communication and HD Ticket DocTypes

2. **Automatic Ticket Categorization**
   - Multi-class classification using Claude 3.5 Haiku
   - Hierarchical category and subcategory assignment
   - Confidence scoring and reasoning

3. **Priority Assignment Automation**
   - Urgency analysis based on content and sentiment
   - Business impact assessment
   - SLA-aware priority determination
   - Customer tier consideration

4. **Information Extraction**
   - Structured data extraction using Claude Tool Calling
   - Automatic field population (customer details, issue summary, error messages)
   - Smart ticket creation

5. **Response Generation**
   - Multiple response options (quick, standard, comprehensive)
   - Context-aware suggestions with conversation history
   - Knowledge base integration

6. **Monitoring and Cost Control**
   - API usage tracking
   - Cost monitoring with budget alerts
   - Performance metrics logging
   - Rate limiting

## Installation

1. Get the app:
   ```bash
   cd frappe-bench
   bench get-app /path/to/helpdesk_ai
   ```

2. Install on your site:
   ```bash
   bench --site your-site.local install-app helpdesk_ai
   ```

3. Configure AI Settings:
   - Go to: Setup > AI Settings
   - Add your Anthropic API key
   - Configure model preferences and budget limits

## Configuration

### API Key Setup

1. Navigate to **AI Settings** DocType
2. Enter your Anthropic API key (stored encrypted)
3. Set your preferred model (claude-3-5-haiku or claude-3-5-sonnet)
4. Configure monthly budget and alert thresholds

### Email Account Setup

1. Configure your Email Account in Frappe to pull emails via IMAP
2. The app will automatically process incoming emails when they arrive
3. Background workers will handle AI analysis

### Custom Fields

The app adds custom fields to HD Ticket:
- `subcategory` - AI-detected subcategory
- `ai_urgency_score` - Urgency score (1-10)
- `ai_sentiment` - Detected sentiment
- `ai_confidence` - Classification confidence
- `custom_affected_products` - Products mentioned
- `custom_error_messages` - Error codes/messages
- `custom_reproduction_steps` - Steps to reproduce

### Background Workers

Ensure background workers are running:
```bash
bench worker --queue default
```

## Usage

### Automatic Processing

Once configured, the app automatically:
1. Processes incoming emails as they arrive
2. Classifies tickets into categories
3. Assigns appropriate priority
4. Generates response suggestions
5. Routes to the right team

### Manual Triggers

You can manually trigger AI analysis:

```python
# From Python
frappe.enqueue(
    'helpdesk_ai.ai_engine.processor.process_ticket',
    ticket_id='HD-TICKET-00001'
)

# Via REST API
POST /api/method/helpdesk_ai.api.analyze_ticket
{
    "ticket_id": "HD-TICKET-00001"
}
```

### Viewing AI Suggestions

Agents can view AI-generated response suggestions in the ticket detail view. The app creates an "AI Response Suggestion" record linked to each ticket with three response options.

## Architecture

```
Email arrives → Communication DocType created → after_insert hook
    ↓
Enqueue background job (non-blocking)
    ↓
Claude API calls (with retry logic)
    ↓
Parse and extract data → Create/Update HD Ticket
    ↓
Store AI analysis → Notify agent
```

## Cost Optimization

- Uses Claude 3.5 Haiku for classification (fast + cheap)
- Uses Claude 3.5 Sonnet for response generation
- Implements prompt caching for knowledge base content
- Rate limiting to control API usage
- Budget alerts at 90% threshold

## Monitoring

Track AI performance:
- Go to **AI Performance Log** to view metrics
- Monitor processing times, token usage, and costs
- Review classification accuracy
- Identify areas for prompt improvement

## Troubleshooting

### Background jobs not processing
- Check if workers are running: `bench worker --queue default`
- View error logs: `bench --site your-site.local console` then `frappe.get_all('Error Log', limit=10)`

### API errors
- Verify API key in AI Settings
- Check rate limits (default: 50 requests/minute)
- Review error logs in Error Log DocType

### Classification accuracy issues
- Review AI Ticket Analysis records
- Adjust category definitions in classification.py
- Add more few-shot examples for edge cases

## Development

### File Structure

```
helpdesk_ai/
├── ai_engine/
│   ├── processor.py           # Main Claude processor
│   ├── email_processor.py     # Email-specific processing
│   ├── ticket_processor.py    # Ticket hooks
│   ├── classification.py      # Category classification
│   ├── priority_analyzer.py   # Priority determination
│   ├── response_generator.py  # Response suggestions
│   └── rate_limiter.py        # API rate limiting
├── helpdesk_ai_integration/
│   └── doctype/               # Custom DocTypes
└── hooks.py                   # Frappe hooks
```

### Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Write tests
5. Submit a pull request

## License

MIT

## Credits

Built with Claude API by Anthropic.
Based on the comprehensive integration guide for Frappe Helpdesk.
