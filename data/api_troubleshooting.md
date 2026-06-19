# API Authentication Troubleshooting Guide

## Overview
This guide covers common authentication errors encountered when using the Acme SaaS Platform API, including OAuth 2.0, Bearer Token, and API Key authentication methods.

---

## Error: 401 Unauthorized

### Cause
The 401 Unauthorized error indicates that the server could not authenticate the request. This is typically caused by:
- An expired or revoked API key
- An incorrectly formatted Authorization header
- A missing Bearer token in the request header
- Attempting to access a resource with insufficient scope

### Resolution Steps

**Step 1 — Verify the Authorization Header Format**
All API requests must include the Authorization header in the following format:
```
Authorization: Bearer <your_api_token>
```
Ensure there are no extra spaces, line breaks, or special characters in the token string.

**Step 2 — Check Token Expiry**
Bearer tokens issued by the OAuth 2.0 flow expire after 3600 seconds (1 hour) by default. To check if your token has expired:
```bash
curl -X GET https://api.acmesaas.com/v1/me \
  -H "Authorization: Bearer YOUR_TOKEN_HERE"
```
If the response contains `"error": "token_expired"`, generate a new token using your refresh token.

**Step 3 — Regenerate API Credentials**
Navigate to Settings → API Credentials → Regenerate Key. Copy the new key immediately and update your `.env` file or secrets manager.

**Step 4 — Verify Correct API Endpoint**
Ensure you are targeting the correct regional endpoint:
- US: `https://api-us.acmesaas.com/v1/`
- EU: `https://api-eu.acmesaas.com/v1/`
- APAC: `https://api-apac.acmesaas.com/v1/`

---

## Error: 403 Forbidden

### Cause
A 403 error means the token is valid but does not have permission to access the requested resource.

### Resolution Steps
1. Review the OAuth scopes granted to your application (Settings → App Permissions).
2. The minimum scopes required for full API access are: `read:data`, `write:data`, `admin:settings`.
3. If scope changes are required, the user account owner must re-authorize the OAuth consent flow.

---

## Error: 429 Too Many Requests (Rate Limiting)

### Cause
API rate limits are enforced at 1000 requests per minute per API key.

### Resolution Steps
1. Implement exponential backoff: wait `2^n + random(0,1)` seconds between retry attempts.
2. Cache frequently requested data locally to reduce API call frequency.
3. Check the `X-RateLimit-Remaining` response header to track your current usage.
4. For higher rate limits, contact support to upgrade to an Enterprise API plan.

---

## Bearer Token Authentication Flow (OAuth 2.0)

### Step 1 — Request an Authorization Code
```
GET https://auth.acmesaas.com/oauth/authorize
  ?client_id=YOUR_CLIENT_ID
  &redirect_uri=https://yourapp.com/callback
  &response_type=code
  &scope=read:data write:data
```

### Step 2 — Exchange Code for Access Token
```bash
POST https://auth.acmesaas.com/oauth/token
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code
&code=AUTH_CODE_HERE
&redirect_uri=https://yourapp.com/callback
&client_id=YOUR_CLIENT_ID
&client_secret=YOUR_CLIENT_SECRET
```

### Step 3 — Use the Access Token
```bash
curl -X GET https://api.acmesaas.com/v1/users \
  -H "Authorization: Bearer ACCESS_TOKEN_HERE" \
  -H "Content-Type: application/json"
```

---

## API Key vs Bearer Token: When to Use Which

| Method       | Use Case                        | Expiry        |
|--------------|---------------------------------|---------------|
| API Key      | Server-to-server integrations   | Never (manual revoke) |
| Bearer Token | User-facing OAuth flows         | 1 hour        |
| Refresh Token| Renewing expired bearer tokens  | 30 days       |

---

## Contact
For persistent authentication issues, contact the Acme SaaS Technical Support team via the portal at support.acmesaas.com or email api-support@acmesaas.com.
