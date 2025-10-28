#!/usr/bin/env python3
"""
Examples of using github_cleanup as a Python module.

This demonstrates how to use the classes and functions programmatically
rather than through the command-line interface.
"""

import os
from pathlib import Path

from github_cleanup import (
    CollaboratorCleaner,
    GitHubClient,
    VisibilityFilter,
    load_allowed_users,
)


def example_basic_usage():
    """Basic usage example."""
    # Initialize client
    token = os.environ.get('GITHUB_TOKEN')
    client = GitHubClient(token)

    # Verify authentication
    success, username = client.verify_authentication()
    if not success:
        print(f"Authentication failed: {username}")
        return

    print(f"Authenticated as: {username}")

    # Load allowed users
    allowed_users = load_allowed_users(Path("allowed_users.txt"))

    # Create cleaner instance
    cleaner = CollaboratorCleaner(
        client=client,
        organization="myorg",
        allowed_users=allowed_users,
        dry_run=True  # Safe by default
    )

    # Run cleanup
    report = cleaner.run(
        visibility=VisibilityFilter.PRIVATE,
        confirm=False  # Skip confirmation for programmatic use
    )

    # Display results
    print(f"\nProcessed {report.repos_processed} repositories")
    print(f"Would remove {report.total_collaborators_removed} collaborators")

    return report


def example_custom_processing():
    """Example with custom processing logic."""
    token = os.environ.get('GITHUB_TOKEN')
    client = GitHubClient(token)

    # Get specific repositories
    repos = client.list_org_repositories(
        "myorg",
        visibility=VisibilityFilter.PRIVATE,
        repo_names=["repo1", "repo2"]
    )

    # Process each repository with custom logic
    for repo in repos:
        repo_name = repo['name']
        print(f"\nProcessing: {repo_name}")

        # Check permissions
        if not client.check_repo_permissions("myorg", repo_name):
            print(f"  Skipping {repo_name}: no admin access")
            continue

        # Get collaborators
        collaborators = client.list_collaborators("myorg", repo_name)

        print(f"  Found {len(collaborators)} collaborators:")
        for collab in collaborators:
            print(f"    - {collab.username} ({collab.permission})")

        # Custom filtering logic
        allowed = {"alice", "bob", "charlie"}
        for collab in collaborators:
            if collab.username.lower() not in allowed:
                print(f"  Would remove: {collab.username}")
                # client.remove_collaborator("myorg", repo_name, collab.username, dry_run=True)


def example_with_error_handling():
    """Example with comprehensive error handling."""
    try:
        token = os.environ.get('GITHUB_TOKEN')
        if not token:
            raise ValueError("GITHUB_TOKEN environment variable not set")

        client = GitHubClient(token)

        # Verify authentication
        success, message = client.verify_authentication()
        if not success:
            raise RuntimeError(f"Authentication failed: {message}")

        # Load allowed users with validation
        allowed_file = Path("allowed_users.txt")
        if not allowed_file.exists():
            raise FileNotFoundError(f"Allowed users file not found: {allowed_file}")

        allowed_users = load_allowed_users(allowed_file)

        if len(allowed_users) == 0:
            raise ValueError("No allowed users loaded")

        # Create and run cleaner
        cleaner = CollaboratorCleaner(
            client=client,
            organization="myorg",
            allowed_users=allowed_users,
            dry_run=True
        )

        report = cleaner.run(confirm=False)

        # Save report
        if report.total_collaborators_removed > 0:
            from github_cleanup import save_json_report
            save_json_report(report, Path("cleanup_report.json"))

        return report

    except FileNotFoundError as e:
        print(f"File error: {e}")
    except ValueError as e:
        print(f"Configuration error: {e}")
    except RuntimeError as e:
        print(f"Runtime error: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")

    return None


def example_progressive_cleanup():
    """Example of progressive cleanup strategy."""
    token = os.environ.get('GITHUB_TOKEN')
    client = GitHubClient(token)
    allowed_users = load_allowed_users(Path("allowed_users.txt"))

    # Stage 1: Test on a single repository
    print("Stage 1: Testing on single repository")
    cleaner = CollaboratorCleaner(client, "myorg", allowed_users, dry_run=True)
    report = cleaner.run(repo_names=["test-repo"], confirm=False)

    if report.repos_processed == 0:
        print("Test repository failed, stopping")
        return

    # Stage 2: Test on private repositories (dry-run)
    print("\nStage 2: Dry-run on private repositories")
    report = cleaner.run(visibility=VisibilityFilter.PRIVATE, confirm=False)

    print(f"Would affect {report.total_collaborators_removed} collaborators")
    user_input = input("Proceed to apply changes? [y/N]: ")

    if user_input.lower() != 'y':
        print("Cancelled by user")
        return

    # Stage 3: Apply changes to private repositories
    print("\nStage 3: Applying changes to private repositories")
    cleaner.dry_run = False
    report = cleaner.run(visibility=VisibilityFilter.PRIVATE, confirm=False)

    print(f"\nRemoved {report.total_collaborators_removed} collaborators")

    # Stage 4: Apply to all repositories
    user_input = input("Proceed to all repositories? [y/N]: ")
    if user_input.lower() == 'y':
        print("\nStage 4: Applying to all repositories")
        report = cleaner.run(visibility=VisibilityFilter.ALL, confirm=False)
        print(f"Final cleanup complete: {report.total_collaborators_removed} removed")


def example_integration_with_monitoring():
    """Example integrating with monitoring/alerting systems."""
    import json
    from datetime import datetime

    token = os.environ.get('GITHUB_TOKEN')
    client = GitHubClient(token)
    allowed_users = load_allowed_users(Path("allowed_users.txt"))

    cleaner = CollaboratorCleaner(client, "myorg", allowed_users, dry_run=False)

    # Run cleanup
    start_time = datetime.now()
    report = cleaner.run(confirm=False)
    end_time = datetime.now()

    # Prepare metrics for monitoring
    metrics = {
        "timestamp": start_time.isoformat(),
        "duration_seconds": (end_time - start_time).total_seconds(),
        "organization": report.organization,
        "repos_processed": report.repos_processed,
        "repos_failed": report.repos_skipped,
        "collaborators_removed": report.total_collaborators_removed,
        "success": report.repos_skipped == 0
    }

    # Send to monitoring system (example)
    # send_to_datadog(metrics)
    # send_to_prometheus(metrics)
    # send_to_cloudwatch(metrics)

    print(json.dumps(metrics, indent=2))

    # Alert on failures
    if report.repos_skipped > 0:
        alert_message = f"GitHub cleanup had {report.repos_skipped} failures"
        # send_slack_alert(alert_message)
        # send_pagerduty_alert(alert_message)
        print(f"ALERT: {alert_message}")


if __name__ == '__main__':
    print("Example 1: Basic Usage")
    print("=" * 60)
    example_basic_usage()

    print("\n\nExample 2: Custom Processing")
    print("=" * 60)
    example_custom_processing()

    print("\n\nExample 3: Error Handling")
    print("=" * 60)
    example_with_error_handling()

    # Uncomment to run interactive examples
    # print("\n\nExample 4: Progressive Cleanup")
    # print("=" * 60)
    # example_progressive_cleanup()

    # print("\n\nExample 5: Monitoring Integration")
    # print("=" * 60)
    # example_integration_with_monitoring()
