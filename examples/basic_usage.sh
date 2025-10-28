#!/bin/bash
# Basic usage examples for github_cleanup.py

# Set your GitHub token (never commit this!)
export GITHUB_TOKEN='your_token_here'

# Example 1: Dry-run on a single test repository
echo "Example 1: Test on single repository"
python ../github_cleanup.py \
    --org myorg \
    --repos test-repo \
    --allowed-file ../allowed_users.example.txt \
    --verbose

# Example 2: Dry-run on all private repositories
echo -e "\n\nExample 2: All private repositories"
python ../github_cleanup.py \
    --org myorg \
    --visibility private \
    --allowed-file ../allowed_users.example.txt

# Example 3: Check specific repositories
echo -e "\n\nExample 3: Multiple specific repositories"
python ../github_cleanup.py \
    --org myorg \
    --repos "repo1,repo2,repo3" \
    --allowed-file ../allowed_users.example.txt \
    --verbose

# Example 4: Actually apply changes (with confirmation)
echo -e "\n\nExample 4: Apply changes with confirmation"
python ../github_cleanup.py \
    --org myorg \
    --visibility private \
    --allowed-file ../allowed_users.example.txt \
    --apply

# Example 5: Apply changes without confirmation (automated)
echo -e "\n\nExample 5: Automated cleanup (no confirmation)"
python ../github_cleanup.py \
    --org myorg \
    --visibility private \
    --allowed-file ../allowed_users.example.txt \
    --apply \
    --yes \
    --output "cleanup_report_$(date +%Y%m%d).json"

# Example 6: Quiet mode for cron jobs
echo -e "\n\nExample 6: Quiet mode"
python ../github_cleanup.py \
    --org myorg \
    --allowed-file ../allowed_users.example.txt \
    --quiet \
    --output report.json
