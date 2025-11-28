# Failover Behavior Documentation

## Overview

This document describes the failover mechanisms and behavior within the multi-service architecture consisting of authentication and payment processing services, with Nginx load balancing and Redis caching.

## System Components

- **Authentication Service (Service A)**: Handles user authentication and JWT token generation
- **Payment Processing Service (Service B)**: Processes payments with state machine validation
- **Nginx Proxy**: Load balancer distributing traffic between service instances
- **PostgreSQL**: Databases for user and payment data persistence
- **Redis**: Caching and idempotency storage

## Failover Scenarios

### Service Instance Failures

#### 1. Single Service Instance Failure
- **Scenario**: One of the service instances (e.g., `auth-service-1`) becomes unresponsive
- **Detection**: Docker health check mechanism detects failure
- **Behavior**:
  - Nginx automatically stops routing traffic to the failed instance
  - All traffic is directed to the remaining healthy instance
  - Docker attempts to restart the failed container based on the `restart: "always"` policy
- **Impact**: Minimal service disruption during failover process (typically under 1-2 seconds)

#### 2. Both Instances of a Service Fail
- **Scenario**: Both instances of a service become unresponsive
- **Detection**: Docker health checks fail, and Nginx cannot route requests
- **Behavior**:
  - Docker attempts to restart both containers based on the `restart: "always"` policy
  - Service becomes unavailable until at least one instance recovers
- **Impact**: Complete service unavailability until recovery occurs

### Nginx Proxy Failures

#### Single Nginx Instance
- **Scenario**: The Nginx proxy fails
- **Detection**: External monitoring detects unresponsive load balancer
- **Behavior**:
  - All services become unreachable to external clients
  - Internal service-to-service communication will still function because direct endpoints are used
  - Docker restarts the Nginx container
- **Impact**: Complete service unavailability until Nginx recovers

### Database Failures

#### PostgreSQL Failures
- **Scenario**: One of the PostgreSQL databases becomes unresponsive
- **Detection**: Service instances detect database connection failures
- **Behavior**:
  - Services dependent on the failed database become partially or fully non-functional
  - Docker health checks detect service failures and restart containers
  - Database connection pooling attempts to reconnect automatically
- **Impact**: Services dependent on the failed database become unavailable until the database recovers


### Redis Failures

#### Redis Instance Failures
- **Scenario**: One of the Redis instances becomes unresponsive
- **Detection**: Service instances detect Redis connection failures
- **Behavior**:
  - Services lose caching functionality for the affected service
  - Token validation may be impacted for the authentication service
  - Webhook idempotency checks may be impacted for the payment service
  - Docker restarts the Redis container based on the `restart: "always"` policy
- **Impact**: Reduced performance due to lack of caching, potential duplicate webhook processing, but services remain functional

## Recovery Process

### Automatic Recovery
1. Docker detects a failed container through health checks
2. Docker stops and restarts the failed container based on the restart policy
3. Once restarted, the container initializes and becomes healthy
4. Nginx automatically resumes routing traffic to the recovered instance

### Service Health Assessment
- Each service has a dedicated health check endpoint (`/health`)
- Docker periodically runs health checks using curl commands
- Health check success is determined by a 200 HTTP status code and a JSON response with `status: "healthy"`
- Services must report as healthy before Nginx resumes routing traffic to them

## Limitations and Considerations

### Current Limitations

1. **Nginx Redundancy**: Only one Nginx instance is configured; failure of this instance results in total unavailability.
2. **Service Dependencies**: If an auth service fails, payment services may be affected since they validate tokens against the auth service.

### Recommended Improvements
2. **Nginx Clustering**: Deploy multiple Nginx instances with a virtual IP or external load balancer
3. **Graceful Degradation**: Implement circuit breakers and fallback mechanisms for non-critical features when Redis is unavailable
4. **Monitoring and Alerting**: Implement comprehensive monitoring to detect and alert on failures before they impact users

## Service-to-Service Communication During Failover

### Authentication Service Availability Impact
- When both authentication service instances are down:
  - Payment services cannot validate authentication tokens
  - Any new requests requiring authentication will fail
  - Existing cached tokens will continue to work until they expire

### Cross-Service Dependencies
- Payment service depends on auth service for token validation
- If auth service is unavailable, payment operations requiring authentication will fail
- The system maintains separation of concerns while enabling service intercommunication through health checks and retry mechanisms
