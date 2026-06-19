# Uptime SLA & Incident Response Policy

## Service Level Agreement (SLA) Overview

Acme SaaS Platform commits to the following uptime guarantees based on subscription tier:

| Plan         | Monthly Uptime SLA | Max Downtime/Month |
|--------------|--------------------|--------------------|
| Free         | 99.0%              | ~7.3 hours         |
| Starter      | 99.5%              | ~3.6 hours         |
| Professional | 99.9%              | ~43.8 minutes      |
| Enterprise   | 99.95%             | ~21.9 minutes      |

**Uptime** is defined as the percentage of time the core platform services (API, Web UI, Database Connectivity) are operational and accessible without critical errors.

---

## What is Covered by the SLA

The following services are covered:
- Core API endpoints (`/api/v1/*`)
- Web application dashboard (`app.acmesaas.com`)
- Authentication services (OAuth 2.0 and API key validation)
- Real-time data synchronization
- Database read/write operations

**Not covered by SLA:**
- Scheduled maintenance windows (notified 72 hours in advance)
- Beta features and preview environments
- Third-party integration failures (e.g., Stripe, Twilio)
- Issues caused by customer-side configuration errors

---

## SLA Credit Policy

If uptime falls below the guaranteed level in any calendar month, eligible customers may request a service credit:

| Uptime Achieved    | Credit (% of monthly fee) |
|--------------------|---------------------------|
| 99.0% – 99.5%      | 10%                       |
| 95.0% – 99.0%      | 25%                       |
| Below 95.0%        | 50%                       |

**How to request an SLA credit:**
1. Submit a ticket at support.acmesaas.com within 30 days of the incident.
2. Include the affected date range and impacted services.
3. Credits are applied to the next billing cycle; they are not paid as cash refunds.
4. SLA credits are only available to Professional and Enterprise plan customers.

---

## Incident Response Procedures

### Severity Levels

**P1 — Critical (Full Outage)**
- Definition: Complete platform unavailability affecting all users.
- Response time: 15 minutes (Enterprise), 30 minutes (Professional).
- Resolution target: 2 hours.
- Communication: Public status page updated every 15 minutes.

**P2 — High (Partial Outage)**
- Definition: Core services degraded or unavailable for a subset of users/regions.
- Response time: 30 minutes.
- Resolution target: 4 hours.
- Communication: Status page updated every 30 minutes.

**P3 — Medium (Feature Impact)**
- Definition: Non-critical features unavailable; core operations functional.
- Response time: 2 hours.
- Resolution target: 8 hours.

**P4 — Low (Minor Issues)**
- Definition: Cosmetic bugs or minor performance degradation.
- Response time: 1 business day.
- Resolution target: 72 hours.

---

## Scheduled Maintenance Windows

- Maintenance is typically performed on **Tuesdays between 02:00–04:00 UTC**.
- All maintenance windows are announced at least **72 hours in advance** via:
  - Email notification to account owners
  - In-app banner notifications
  - Status page at status.acmesaas.com
- Emergency maintenance may occur with shorter notice for critical security patches.

---

## Monitoring Your Service Health

- Real-time platform status: **status.acmesaas.com**
- Subscribe to status updates: status.acmesaas.com/subscribe
- API health endpoint: `GET https://api.acmesaas.com/v1/health`
- Historical uptime reports: Available in your dashboard under Settings → Reports → Uptime.

---

## Escalating an Ongoing Incident

For active P1/P2 incidents affecting your production environment:

1. First, check status.acmesaas.com to confirm if a known incident is in progress.
2. If no incident is listed, submit a P1 ticket at support.acmesaas.com.
3. Enterprise customers: Call the 24/7 emergency hotline provided in your onboarding documentation.
4. Include in your report: affected service, region, number of users impacted, and error codes observed.

**Enterprise SLA Breach Escalation:**
If the Enterprise SLA is breached, contact your dedicated Customer Success Manager directly. Include your incident report and request an SLA credit review within 30 days.

---

## Business Impact Guidance

For business teams evaluating operational risk, key figures to communicate:

- **Estimated Downtime Cost**: Calculated as (Monthly Revenue / 730 hours) × Downtime Hours.
- **Current Incident Status**: Always check status.acmesaas.com before escalating internally.
- **Resolution Timeline Commitment**: P1 incidents are resolved or have a mitigation in place within 2 hours.
- **Post-Incident Reports (PIR)**: Available to Professional and Enterprise customers within 5 business days of a P1/P2 incident.

---

*For questions about the SLA, contact enterprise@acmesaas.com.*
