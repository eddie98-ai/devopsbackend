# Database Restore Procedure

This document provides detailed instructions for restoring PostgreSQL databases from backup files in the multi-service architecture.

## Prerequisites

- Docker and docker-compose running on your system
- Access to the backup files stored in `./back_ups/` directory
- Administrative access to stop and start services

## Before You Begin

1. **Identify the Backup File:**
   - Navigate to the `back_ups` directory
   - Find the backup file you want to restore (files follow the format `backup_{db_name}_{timestamp}.sql.gz`)
   - Note the database name and timestamp

2. **Stop Services:**
   ```
   cd /path/to/DevOpsBknd/nginx  
   docker-compose down
   ```

3. **Verify Containers:**
   ```
   docker ps  # Ensure no PostgreSQL containers are running
   ```

## Step-by-Step Restore Procedure

### 1. Identify Your Backup File

Locate the appropriate backup file in your `back_ups` directory based on the database name and timestamp:

```bash
ls -la back_ups/
```

Look for files like:
- `backup_auth_db_2025-11-27_16-53-19.sql.gz` for authentication database
- `backup_payment_db_2025-11-27_16-53-19.sql.gz` for payment database

### 2. Start Only the Target Database Container

Start only the PostgreSQL container for the database you want to restore:

Example: authentication database:
```bash
cd /path/to/DevOpsBknd/nginx
docker-compose up -d auth-db-1
```


### 3. Copy Backup File to Container

Copy the compressed backup file to the target container:

```bash
docker cp ./back_ups/backup_{db_name}_{timestamp}.sql.gz your_postgres_container:/tmp/
```

Replace `{db_name}`, `{timestamp}`, and `your_postgres_container` with actual values.

Example for auth database:
```bash
docker cp ./back_ups/backup_auth_db_2025-11-27_16-53-19.sql.gz auth-db-1:/tmp/
```

### 4. Enter the Database Container

Access the PostgreSQL container:

```bash
docker exec -it your_postgres_container bash
```

### 5. Decompress the Backup File

In the container, decompress the backup file:

```bash
gunzip /tmp/backup_{db_name}_{timestamp}.sql.gz
```

### 6. Restore the Database

Execute the restore command in the container. You'll need the database name, user, and password from your .env file:

Example Authentication Database:
```bash
psql -U auth_user -d auth_db -f /tmp/backup_auth_db_YYYY-MM-DD_HH-MM-SS.sql
```


### 7. Verify the Restore

After the restore completes, verify the data:

```bash
psql -U db_user -d db_name
\dt  # List tables
SELECT COUNT(*) FROM your_table_name;  # Check record counts
\q  # Exit psql
```

### 8. Exit the Container

```bash
exit
```

### 9. Restart the Full System

Stop the individual database container and start the complete system:

```bash
docker-compose down
docker-compose up -d
```

## Complete System Restore

If you need to restore both databases:

1. Follow the above steps for the authentication database
2. Then follow the same steps for the payment database
3. Restart the full system afterward

## Alternative Method: Direct Restore Without Container Copy

You can also restore directly using Docker without copying files:

1. **Identify the backup file path on your host:**
   ```bash
   BACKUP_PATH="/full/path/to/DevOpsBknd/backup/back_ups/backup_{db_name}_{timestamp}.sql.gz"
   ```

2. **Decompress the backup locally:**
   ```bash
   gunzip -c $BACKUP_PATH | docker exec -i your_postgres_container psql -U db_user -d db_name
   ```

Example:
```bash
gunzip -c ./back_ups/backup_auth_db_2025-11-27_16-53-19.sql.gz | docker exec -i auth-db-1 psql -U auth_user -d auth_db
```

## Troubleshooting

### Common Issues and Solutions:

1. **Permission Errors:**
   - Ensure the backup file has proper read permissions
   - Use `chmod 644 backup_file.sql.gz` if needed

2. **Database Connection Issues:**
   - Verify the database container is running: `docker ps`
   - Confirm the database name, user, and password in your .env file



## Post-Restore Verification

1. **Check Service Health:**
   ```bash
   docker-compose ps
   ```

2. **Verify Application Response:**
   - Test the health endpoints: `curl http://localhost:8000/health` (for each service)
   - Perform basic functionality tests
