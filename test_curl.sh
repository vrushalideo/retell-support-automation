curl -X POST http://127.0.0.1:8080/create-ticket \
  -H "Content-Type: application/json" \
  -d '{"caller_name": "Tony Stark", "phone_number": "+14159876543", "issue_description": "Webhook timeout error", "error_type": "webhook_timeout", "sentiment": "negative", "priority": "P1"}'