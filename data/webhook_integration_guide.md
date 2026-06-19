# Webhook Integration Guide

## Overview
Webhooks allow your application to receive real-time HTTP notifications from the Acme SaaS Platform when specific events occur. This guide covers webhook configuration, payload structure, signature verification, and error handling.

---

## Supported Webhook Events

| Event                    | Description                                    |
|--------------------------|------------------------------------------------|
| `user.created`           | A new user account was created                 |
| `user.updated`           | User profile information was modified          |
| `user.deleted`           | A user account was deleted                     |
| `subscription.created`   | A new subscription was started                 |
| `subscription.upgraded`  | Subscription plan was upgraded                 |
| `subscription.cancelled` | Subscription was cancelled                     |
| `payment.succeeded`      | A payment was successfully processed           |
| `payment.failed`         | A payment attempt failed                       |
| `api.key_rotated`        | An API key was regenerated                     |
| `data.export_ready`      | A requested data export is available           |

---

## Setting Up a Webhook Endpoint

### Step 1 — Create an HTTPS Endpoint
Your webhook endpoint must be publicly accessible over HTTPS. Example using Flask:
```python
from flask import Flask, request, abort
import hmac, hashlib

app = Flask(__name__)
WEBHOOK_SECRET = "your_webhook_secret"

@app.route("/webhook", methods=["POST"])
def handle_webhook():
    payload = request.get_data()
    sig_header = request.headers.get("X-Acme-Signature")
    
    # Verify signature
    expected = "sha256=" + hmac.new(
        WEBHOOK_SECRET.encode(), payload, hashlib.sha256
    ).hexdigest()
    
    if not hmac.compare_digest(expected, sig_header):
        abort(400, "Invalid signature")
    
    event = request.json
    print(f"Received event: {event['type']}")
    return "", 200
```

### Step 2 — Register the Webhook
1. Navigate to Platform Settings → Integrations → Webhooks.
2. Click "Add Webhook Endpoint."
3. Enter your HTTPS endpoint URL.
4. Select the events you want to subscribe to.
5. Click "Save." A webhook secret will be generated — copy and store it securely.

### Step 3 — Test Your Webhook
Use the "Send Test Event" button in the webhook settings to trigger a test payload to your endpoint.

---

## Webhook Payload Structure

All webhook events follow this structure:
```json
{
  "id": "evt_1A2B3C4D5E6F",
  "type": "payment.succeeded",
  "created_at": "2025-01-15T10:30:00Z",
  "api_version": "2025-01",
  "data": {
    "object": {
      "id": "pay_7G8H9I0J",
      "amount": 9900,
      "currency": "usd",
      "customer_id": "cus_K1L2M3",
      "status": "succeeded"
    }
  }
}
```

---

## Signature Verification

Every webhook request includes an `X-Acme-Signature` header containing an HMAC-SHA256 signature. **Always verify this signature** to ensure the request originated from Acme SaaS and was not tampered with.

Verification formula:
```
Expected Signature = "sha256=" + HMAC_SHA256(webhook_secret, raw_request_body)
```

---

## Retry Policy

If your endpoint returns a non-2xx HTTP status code or times out (>30 seconds), Acme SaaS will retry the webhook:
- Attempt 1: Immediately
- Attempt 2: 5 minutes later
- Attempt 3: 30 minutes later
- Attempt 4: 2 hours later
- Attempt 5: 8 hours later
After 5 failed attempts, the webhook event is marked as permanently failed and logged in the Webhook Event Log (Platform Settings → Integrations → Webhooks → Event Log).

---

## Best Practices

1. **Respond quickly**: Return HTTP 200 immediately and process the event asynchronously.
2. **Idempotency**: Use the event `id` field to prevent processing duplicate events.
3. **Signature verification**: Always verify the `X-Acme-Signature` header before processing.
4. **Monitor failures**: Check the Event Log regularly for failed deliveries.
5. **Use HTTPS only**: HTTP endpoints are not supported for security reasons.

---

## Troubleshooting Webhook Issues

**Problem: Not receiving webhooks**
- Verify your endpoint URL is publicly accessible (test with `curl -X POST https://your-endpoint.com/webhook`).
- Check that the endpoint returns HTTP 200 within 30 seconds.
- Confirm the events you want are selected in the webhook subscription settings.

**Problem: Signature verification failing**
- Ensure you are using the raw request body (not parsed JSON) for verification.
- Confirm you are using the correct webhook secret (Settings → Webhooks → View Secret).

---

*For webhook integration support, contact api-support@acmesaas.com.*
