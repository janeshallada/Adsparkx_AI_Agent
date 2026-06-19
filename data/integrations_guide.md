# Third-Party Integrations Guide

## Overview
Acme SaaS supports native integrations with over 50 third-party tools. This guide covers how to configure, troubleshoot, and manage integrations.

---

## Available Native Integrations

### Productivity & Collaboration
- **Slack**: Receive real-time notifications for workspace events in Slack channels.
- **Microsoft Teams**: Push alerts and reports to Teams channels.
- **Google Workspace**: Sync users via Google SSO; import/export data to Google Sheets.
- **Notion**: Export workspace reports and documentation to Notion pages.

### CRM & Sales
- **Salesforce**: Bi-directional sync of customer records and support tickets.
- **HubSpot**: Import contacts; push support events to HubSpot timelines.
- **Pipedrive**: Sync deal data and customer interactions.

### DevOps & Engineering
- **GitHub**: Link support tickets to GitHub issues; auto-close on PR merge.
- **Jira**: Create and sync Jira tickets from within the Acme SaaS support portal.
- **PagerDuty**: Trigger on-call alerts for P1 incidents detected by the platform.
- **Datadog**: Forward platform performance metrics to Datadog dashboards.

### Payment & Finance
- **Stripe**: Native payment processing (pre-configured; no additional setup required).
- **QuickBooks**: Export invoices and billing records to QuickBooks.
- **Xero**: Sync subscription billing data to Xero accounts.

---

## Configuring a Slack Integration

### Step 1 — Connect Slack
1. Go to Platform Settings → Integrations → Slack.
2. Click "Connect to Slack."
3. Authorize the Acme SaaS app in your Slack workspace.
4. Select the default notification channel (e.g., `#support-alerts`).

### Step 2 — Configure Notification Rules
Choose which events send Slack notifications:
- New support ticket created
- P1/P2 incident detected
- Payment failure
- User account changes

### Step 3 — Test the Integration
Click "Send Test Notification" to confirm the connection is working.

---

## Configuring Salesforce CRM Sync

### Prerequisites
- Salesforce Professional, Enterprise, or Unlimited edition.
- A Salesforce API user with "API Enabled" permission.

### Configuration Steps
1. Go to Platform Settings → Integrations → Salesforce.
2. Enter your Salesforce instance URL (e.g., `https://yourcompany.my.salesforce.com`).
3. Authenticate using OAuth 2.0 (click "Connect with Salesforce").
4. Map Acme SaaS fields to Salesforce objects:
   - Acme User → Salesforce Contact
   - Acme Workspace → Salesforce Account
   - Support Ticket → Salesforce Case
5. Set sync frequency: Real-time, Hourly, or Daily.
6. Click "Enable Sync."

---

## Single Sign-On (SSO) Configuration

Acme SaaS supports SSO via SAML 2.0 and OpenID Connect (OIDC).

### Supported Identity Providers
- Okta
- Azure Active Directory (Microsoft Entra ID)
- Google Workspace
- OneLogin
- PingIdentity

### SSO Setup (SAML 2.0)
1. Go to Workspace Settings → Security → Single Sign-On.
2. Click "Configure SSO."
3. Select your identity provider.
4. Copy the Acme SaaS Service Provider (SP) metadata URL and import it into your identity provider.
5. Copy the Identity Provider (IdP) SSO URL and X.509 certificate from your IdP and paste them in the Acme SaaS SSO settings.
6. Enable SSO and test with one user account before enforcing it workspace-wide.
7. To enforce SSO for all members: toggle "Require SSO for all members."

**Note**: When SSO is enforced, users can no longer log in with username/password. Ensure at least one emergency admin account is excluded from SSO enforcement.

---

## Troubleshooting Integration Errors

### Error: "OAuth Callback Failed" (Slack / Salesforce / GitHub)
- **Cause**: The OAuth redirect URI doesn't match the registered URI.
- **Fix**: Ensure the callback URI in your third-party app settings matches exactly: `https://app.acmesaas.com/integrations/callback`.

### Error: "Sync Failed — Permission Denied" (Salesforce)
- **Cause**: The Salesforce API user lacks required permissions.
- **Fix**: Grant "Modify All Data" and "API Enabled" permissions to the integration user profile.

### Error: "SSO Login Loop"
- **Cause**: Clock skew between Acme SaaS servers and the IdP (SAML assertion timing).
- **Fix**: Ensure NTP is synchronized on the IdP server. SAML assertions are valid for 5 minutes; a clock difference >2 minutes causes loop issues.

---

## Disabling an Integration

1. Go to Platform Settings → Integrations → [Integration Name].
2. Click "Disconnect" or "Disable."
3. Confirm the action.
4. Any data synced to the third-party system will remain there; it is not deleted upon disconnect.

---

*For integration support, email integrations@acmesaas.com.*
