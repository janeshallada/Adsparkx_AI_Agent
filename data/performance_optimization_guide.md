# Platform Performance Optimization Guide

## Overview
This guide provides best practices and technical recommendations for maximizing the performance of your Acme SaaS integration, including API call optimization, caching strategies, and query performance tuning.

---

## 1. API Request Optimization

### Minimize API Round-Trips with Batch Endpoints

Instead of making individual API calls for each record, use batch endpoints to process multiple operations in a single request:

```
# Single-record approach (inefficient — 100 API calls)
for user_id in user_ids:
    GET /api/v1/users/{user_id}

# Batch approach (efficient — 1 API call)
POST /api/v1/users/batch
Body: { "ids": ["user_1", "user_2", ..., "user_100"] }
```

Batch endpoints support up to 100 records per request.

### Use Field Filtering to Reduce Payload Size

Specify only the fields you need using the `fields` query parameter:
```
GET /api/v1/users?fields=id,email,name
```
This can reduce response payload size by 60–80% for resource-heavy endpoints.

### Enable Response Compression

Include the `Accept-Encoding: gzip` header in requests to enable gzip compression of responses:
```
curl -H "Accept-Encoding: gzip" https://api.acmesaas.com/v1/data
```

---

## 2. Caching Strategies

### HTTP Cache Headers

All Acme SaaS API responses include standard HTTP cache headers:
- `Cache-Control: max-age=300` — Response is cacheable for 5 minutes.
- `ETag: "abc123"` — Use conditional requests with `If-None-Match` to avoid downloading unchanged data.
- `Last-Modified` — Use with `If-Modified-Since` for conditional GET requests.

### Implementing a Local Cache Layer

For high-frequency read operations, implement a local Redis cache:

```python
import redis
import json

cache = redis.Redis(host='localhost', port=6379, decode_responses=True)
CACHE_TTL = 300  # 5 minutes

def get_user_with_cache(user_id: str, api_client) -> dict:
    cache_key = f"user:{user_id}"
    cached = cache.get(cache_key)
    if cached:
        return json.loads(cached)
    
    user = api_client.get_user(user_id)
    cache.setex(cache_key, CACHE_TTL, json.dumps(user))
    return user
```

---

## 3. Database Query Optimization

### Use Pagination for Large Datasets

Always paginate results to avoid timeouts and memory issues:
```
GET /api/v1/records?page=1&per_page=100&sort=created_at:desc
```
Maximum `per_page` is 500 records. Default is 20 records.

### Index Frequently Filtered Fields

If using the Acme SaaS database integration, ensure your custom schema has indexes on fields used in frequent queries:
- Add indexes on `email`, `created_at`, `status`, and any custom identifier fields.
- Avoid filtering on unindexed JSONB fields in PostgreSQL; extract commonly queried fields into dedicated columns.

### Optimize Search Queries

Use the platform's built-in search API rather than loading and filtering all records:
```
GET /api/v1/search?q=john@example.com&types=users,contacts&limit=10
```

---

## 4. Rate Limit Management

### Rate Limits by Plan

| Plan         | Requests/Minute | Requests/Day   |
|--------------|-----------------|----------------|
| Free         | 60              | 1,000          |
| Starter      | 300             | 10,000         |
| Professional | 1,000           | 100,000        |
| Enterprise   | 5,000           | Unlimited       |

### Monitoring Rate Limit Usage

All API responses include rate limit headers:
```
X-RateLimit-Limit: 1000
X-RateLimit-Remaining: 847
X-RateLimit-Reset: 1705312800
```

### Handling Rate Limit Errors (429)

Implement exponential backoff with jitter:
```python
import time, random

def api_call_with_retry(func, *args, max_retries=5):
    for attempt in range(max_retries):
        try:
            return func(*args)
        except RateLimitError:
            if attempt == max_retries - 1:
                raise
            wait = (2 ** attempt) + random.uniform(0, 1)
            time.sleep(wait)
```

---

## 5. Webhook Performance

### Use Asynchronous Processing

Process webhook payloads asynchronously to return HTTP 200 immediately:
```python
from celery import Celery
app = Celery('tasks')

@app.route('/webhook', methods=['POST'])
def webhook_handler():
    payload = request.json
    process_webhook.delay(payload)  # Process asynchronously
    return '', 200  # Respond immediately

@app.task
def process_webhook(payload):
    # Heavy processing here
    pass
```

### Implement Webhook Event Deduplication

Store processed event IDs to handle duplicate deliveries:
```python
processed_events = set()  # Use Redis in production

def handle_event(event_id: str, event_data: dict):
    if event_id in processed_events:
        return  # Skip duplicate
    processed_events.add(event_id)
    # Process event
```

---

## 6. Monitoring & Diagnostics

### Platform-Level Metrics Endpoint
```
GET /api/v1/metrics
Authorization: Bearer YOUR_TOKEN
```
Returns: API latency percentiles (p50, p95, p99), error rates, active connections.

### Setting Up Alerts
Configure performance alerts in Platform Settings → Monitoring → Alerts:
- API error rate > 1%: Email notification
- Response time p99 > 2 seconds: PagerDuty alert
- Rate limit utilization > 80%: Slack notification

---

*For performance engineering support, contact api-support@acmesaas.com.*
