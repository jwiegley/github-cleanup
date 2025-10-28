#!/bin/bash
# Example cron job script for automated cleanup
# Add to crontab: 0 2 * * * /path/to/cron_example.sh

# Configuration
SCRIPT_DIR="/path/to/github-cleanup"
ORG="myorg"
ALLOWED_FILE="${SCRIPT_DIR}/allowed_users.txt"
REPORT_DIR="${SCRIPT_DIR}/reports"
DATE=$(date +%Y%m%d_%H%M%S)

# Ensure report directory exists
mkdir -p "${REPORT_DIR}"

# Set GitHub token from environment or secure location
# Option 1: From environment
export GITHUB_TOKEN="${GITHUB_TOKEN}"

# Option 2: From secure file (better for production)
# export GITHUB_TOKEN=$(cat /secure/path/github_token)

# Option 3: From secrets manager (best for production)
# export GITHUB_TOKEN=$(aws secretsmanager get-secret-value --secret-id github-token --query SecretString --output text)

# Run cleanup
python "${SCRIPT_DIR}/github_cleanup.py" \
    --org "${ORG}" \
    --allowed-file "${ALLOWED_FILE}" \
    --visibility private \
    --apply \
    --yes \
    --quiet \
    --output "${REPORT_DIR}/cleanup_${DATE}.json" 2>&1 | tee "${REPORT_DIR}/cleanup_${DATE}.log"

# Check exit code
if [ $? -eq 0 ]; then
    echo "Cleanup completed successfully at $(date)" >> "${REPORT_DIR}/success.log"
else
    echo "Cleanup failed at $(date)" >> "${REPORT_DIR}/error.log"
    # Send alert (e.g., email, Slack, PagerDuty)
    # ./send_alert.sh "GitHub cleanup failed for ${ORG}"
fi

# Cleanup old reports (keep last 30 days)
find "${REPORT_DIR}" -name "cleanup_*.json" -mtime +30 -delete
find "${REPORT_DIR}" -name "cleanup_*.log" -mtime +30 -delete
