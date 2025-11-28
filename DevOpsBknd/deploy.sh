#!/bin/bash

# ==================================================
# Zero-Downtime Deployment Script for Ubuntu
# Using Docker Compose v2 (docker compose)
# ==================================================

set -e

# --- Configuration ---
COMPOSE_FILE="./nginx/docker-compose.yml"
SERVICES=("auth-service-1" "auth-service-2" "payment-service-1" "payment-service-2")
PREVIOUS_TAGS=()  # store previous image tags for rollback
HEALTH_TIMEOUT=120 # seconds to wait for health check

# Ensure script is run with sudo
if [ "$EUID" -ne 0 ]; then
    echo "Please run this script with sudo."
    exit 1
fi

echo "Pulling latest images..."
docker compose -f $COMPOSE_FILE pull

# Save previous image tags for rollback
for service in "${SERVICES[@]}"; do
    if docker ps -a --format '{{.Names}}' | grep -q "^$service\$"; then
        PREVIOUS_TAGS+=("$(docker inspect --format='{{.Config.Image}}' $service)")
    else
        PREVIOUS_TAGS+=("")  # No previous image
    fi
done

# --- Rolling update ---
for service in "${SERVICES[@]}"; do
    echo "Updating $service..."
    docker compose -f $COMPOSE_FILE up -d --no-deps $service

    # Wait for health check
    echo "Waiting for $service to become healthy..."
    elapsed=0
    while [ "$elapsed" -lt "$HEALTH_TIMEOUT" ]; do
        STATUS=$(docker inspect --format='{{.State.Health.Status}}' $service 2>/dev/null || echo "unhealthy")
        if [ "$STATUS" == "healthy" ]; then
            echo "$service is healthy ?"
            break
        fi
        sleep 5
        elapsed=$((elapsed+5))
        echo -n "."
    done

    if [ "$STATUS" != "healthy" ]; then
        echo "$service failed to become healthy after $HEALTH_TIMEOUT seconds ?"
        ALL_HEALTHY=false
        break
    fi
done

# --- Validate deployment ---
if [ "$ALL_HEALTHY" == "false" ]; then
    echo "Deployment failed! Starting rollback..."

    for idx in "${!SERVICES[@]}"; do
        svc=${SERVICES[$idx]}
        tag=${PREVIOUS_TAGS[$idx]}
        if [ -n "$tag" ]; then
            echo "Rolling back $svc to previous image $tag"
            docker tag $tag $svc:rollback
            docker compose -f $COMPOSE_FILE up -d --no-deps $svc
        fi
    done
    exit 1
fi

echo "Deployment completed successfully! ??"
