#!/bin/bash

# =====================================================
# Multi-DB Backup Script for Docker PostgreSQL
# Auto-detects numeric suffixes for auth-db* and payment-db*
# =====================================================

# Config
ENV_FILE="./.env"
BACKUP_DIR="./back_ups"
RETENTION_DAYS=7

mkdir -p "$BACKUP_DIR"

# Load environment variables
if [ -f "$ENV_FILE" ]; then
    export $(grep -v '^#' $ENV_FILE | xargs)
else
    echo "[ERROR] .env file not found!"
    exit 1
fi

echo "[INFO] Starting multi-DB backup process..."
echo "[INFO] Detecting PostgreSQL containers..."

# Get all running Docker containers with "auth-db" or "payment-db" in name
CONTAINERS=$(docker ps --format "{{.Names}}" | grep -E "auth-db|payment-db")

if [ -z "$CONTAINERS" ]; then
    echo "[ERROR] No PostgreSQL containers detected."
    exit 1
fi

DATE=$(date +"%Y-%m-%d_%H-%M-%S")

# Loop through each container
for container in $CONTAINERS; do
    if [[ $container == auth-db* ]]; then
        DB_NAME="$AUTH_DB_NAME"
        DB_USER="$AUTH_DB_USER"
        DB_PASS="$AUTH_DB_PASSWORD"
    elif [[ $container == payment-db* ]]; then
        DB_NAME="$PAYMENT_DB_NAME"
        DB_USER="$PAYMENT_DB_USER"
        DB_PASS="$PAYMENT_DB_PASSWORD"
    else
        echo "[WARNING] Unknown container '$container'. Skipping..."
        continue
    fi

    FILENAME="backup_${DB_NAME}_${DATE}.sql.gz"
    OUT="${BACKUP_DIR}/${FILENAME}"

    echo "[INFO] Backing up $DB_NAME from container $container..."
    docker exec -e PGPASSWORD="$DB_PASS" "$container" pg_dump -U "$DB_USER" "$DB_NAME" | gzip > "$OUT"

    if [ $? -eq 0 ]; then
        echo "[INFO] Backup saved to $OUT"
    else
        echo "[ERROR] Backup failed for $DB_NAME"
    fi
done

# Apply retention policy
echo "[INFO] Applying retention policy (keep last $RETENTION_DAYS days)..."
find "$BACKUP_DIR" -type f -name "*.gz" -mtime +$RETENTION_DAYS -exec rm -f {} \;

echo "[DONE] Backup process completed."
