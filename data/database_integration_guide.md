# Database Integration Guide

## Overview
This guide explains how to connect your application to the Acme SaaS Platform's database integration layer, including configuration, common error codes, and troubleshooting procedures.

---

## Supported Databases

| Database       | Driver Required         | Min Version | Status    |
|----------------|-------------------------|-------------|-----------|
| PostgreSQL     | `psycopg2` / `asyncpg`  | 12.0+       | Supported |
| MySQL          | `mysql-connector-python` | 8.0+       | Supported |
| MongoDB        | `pymongo`               | 4.4+        | Supported |
| SQLite         | Built-in                | 3.35+       | Dev only  |
| Redis          | `redis-py`              | 6.0+        | Supported |

---

## Configuration

### Environment Variables
Set the following environment variables in your application:

```bash
DB_HOST=your-db-host.acmesaas.com
DB_PORT=5432
DB_NAME=your_database_name
DB_USER=your_db_username
DB_PASSWORD=your_db_password
DB_SSL_MODE=require
DB_POOL_SIZE=10
DB_MAX_OVERFLOW=20
```

### Connection String Format (PostgreSQL)
```
postgresql://DB_USER:DB_PASSWORD@DB_HOST:DB_PORT/DB_NAME?sslmode=require
```

---

## Common Internal Errors

### Error: CONNECTION_TIMEOUT
**Description:** The application could not establish a connection to the database within the configured timeout window (default: 30 seconds).

**Root Causes:**
- Database host is unreachable (network issue or firewall rule)
- DB_HOST or DB_PORT is misconfigured
- Database server is under high load

**Resolution:**
1. Verify that DB_HOST and DB_PORT are correct in your environment variables.
2. Check that your IP address is whitelisted in the database firewall rules (Platform Settings → Database → Firewall Rules).
3. Test connectivity: `telnet your-db-host.acmesaas.com 5432`
4. Increase the connection timeout: set `DB_CONNECT_TIMEOUT=60`.

---

### Error: INTERNAL_DATABASE_ERROR / Error Code 500
**Description:** An unexpected internal error occurred during query execution.

**Root Causes:**
- Malformed SQL query or ORM misconfiguration
- Database schema version mismatch
- Disk space exhaustion on the database server
- Transaction deadlock

**Resolution Steps:**
1. Check the application error logs for the full stack trace.
2. Run database health check: `GET /api/v1/database/health`
3. Verify schema migrations are up to date: run `flask db upgrade` or `alembic upgrade head`.
4. If a deadlock is suspected, analyze the slow query log in Platform Settings → Database → Query Analytics.
5. Contact support with the full error trace and the timestamp of the incident.

---

### Error: SSL_CERTIFICATE_VERIFY_FAILED
**Description:** The database connection was rejected because SSL certificate verification failed.

**Resolution:**
1. Ensure `DB_SSL_MODE=require` (not `disable`).
2. Download the current CA certificate bundle from Platform Settings → Database → SSL Certificates.
3. Set the CA cert path: `DB_SSL_CA_CERT=/path/to/ca-cert.pem`.

---

## Connection Pooling Best Practices

1. **Set appropriate pool size**: `DB_POOL_SIZE` should be ≤ (max database connections / number of application instances).
2. **Use connection timeouts**: Always set `DB_CONNECT_TIMEOUT` to prevent hung requests.
3. **Enable health checks**: Set `DB_POOL_PRE_PING=true` to validate connections before use.
4. **Monitor pool usage**: Use the `/api/v1/database/metrics` endpoint to monitor active/idle connections.

---

## Database Backup & Recovery

- Automated backups are performed daily at 02:00 UTC.
- Backups are retained for 30 days (Professional plan) or 90 days (Enterprise plan).
- To restore a backup: Platform Settings → Database → Restore Backup → Select date.
- Point-in-time recovery is available for Enterprise plans (contact support).

---

## Escalation Path for Database Issues

1. Check the Status Page at status.acmesaas.com for platform-wide incidents.
2. Run the self-diagnostic tool: `GET /api/v1/database/diagnose`.
3. Submit a ticket at support.acmesaas.com with logs, error codes, and your DB_HOST configuration (never share passwords).
4. Critical production outages: Call the Enterprise support hotline immediately.
