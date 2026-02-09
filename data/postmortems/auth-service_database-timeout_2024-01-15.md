---
service_name: auth-service
error_type: database-timeout
date: 2024-01-15
severity: high
---

# Database Connection Timeout - Auth Service

## Incident Summary

On January 15, 2024, the authentication service experienced widespread database connection timeouts, affecting user login functionality for approximately 45 minutes.

## Timeline

- **10:30 AM**: First alerts triggered for increased error rates
- **10:35 AM**: Engineering team notified
- **10:45 AM**: Root cause identified - database connection pool exhaustion
- **11:00 AM**: Mitigation deployed - increased connection pool size
- **11:15 AM**: Service fully recovered

## Root Cause

The database connection pool was configured with a maximum of 20 connections. During a traffic spike (3x normal load), the pool was exhausted, causing new requests to timeout while waiting for available connections.

## Error Pattern

```
ERROR: Database connection timeout
Failed to acquire connection from pool after 30s
Pool stats: active=20, idle=0, waiting=150
```

## Resolution

1. **Immediate Fix**: Increased connection pool size from 20 to 50
2. **Configuration Changes**:
   - Set connection timeout to 10s (down from 30s)
   - Enabled connection pool monitoring
   - Added circuit breaker for database calls

## Prevention Measures

- Implemented auto-scaling for connection pool based on load
- Added alerting for connection pool utilization > 70%
- Configured graceful degradation for auth service

## Related Services

- auth-service
- user-profile-service (dependent)
