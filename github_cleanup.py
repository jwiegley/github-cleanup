#!/usr/bin/env python3
"""
GitHub Collaborator Cleanup Tool

This script removes unauthorized DIRECT collaborators from GitHub organization repositories.
It only processes users with "direct access" (individually added), not users who have
access through team membership or organization-level permissions.

It provides comprehensive filtering, dry-run mode, and detailed reporting capabilities.

Author: GitHub Cleanup Tool
License: MIT
"""

import argparse
import json
import logging
import os
import sys
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List, Dict, Set, Optional, Any
from urllib.parse import parse_qs, urlparse

import requests


# Exit codes
EXIT_SUCCESS = 0
EXIT_ERROR = 1
EXIT_AUTH_ERROR = 2

# API Configuration
GITHUB_API_BASE = "https://api.github.com"
DEFAULT_DELAY = 0.5
DEFAULT_PER_PAGE = 100
MAX_RETRIES = 3
BACKOFF_FACTOR = 2


@dataclass
class CollaboratorInfo:
    """Information about a repository collaborator."""
    username: str
    permission: str
    repo_name: str
    is_authorized: bool
    removal_status: Optional[str] = None
    error: Optional[str] = None


@dataclass
class RepositoryResult:
    """Results for a single repository."""
    name: str
    visibility: str
    unauthorized_count: int
    authorized_count: int
    error_count: int
    collaborators: List[CollaboratorInfo]


@dataclass
class SummaryReport:
    """Overall summary of the cleanup operation."""
    total_repos_processed: int
    total_repos_with_errors: int
    total_collaborators_checked: int
    total_unauthorized_found: int
    total_removed: int
    total_removal_failures: int
    repositories: List[RepositoryResult]


class RateLimitError(Exception):
    """Raised when GitHub API rate limit is exceeded."""
    pass


class AuthenticationError(Exception):
    """Raised when GitHub authentication fails."""
    pass


class GitHubAPIClient:
    """Client for interacting with GitHub API with rate limiting and retry logic."""

    def __init__(self, token: str, delay: float = DEFAULT_DELAY, verbose: bool = False):
        """
        Initialize GitHub API client.

        Args:
            token: GitHub personal access token
            delay: Delay in seconds between API calls
            verbose: Enable verbose logging
        """
        self.token = token
        self.delay = delay
        self.verbose = verbose
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"token {token}",
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "GitHub-Collaborator-Cleanup-Tool"
        })
        self.logger = logging.getLogger(__name__)

    def _apply_delay(self, operation: str = "API call") -> None:
        """Apply rate limiting delay."""
        if self.delay > 0:
            if self.verbose:
                self.logger.debug(f"Applying {self.delay}s delay before {operation}")
            time.sleep(self.delay)

    def _handle_rate_limit(self, response: requests.Response) -> None:
        """
        Handle GitHub API rate limiting.

        Args:
            response: Response object from requests

        Raises:
            RateLimitError: If rate limit is exceeded and reset time is in future
        """
        if response.status_code == 403:
            rate_limit_remaining = response.headers.get("X-RateLimit-Remaining", "")
            if rate_limit_remaining == "0":
                reset_time = int(response.headers.get("X-RateLimit-Reset", 0))
                current_time = int(time.time())
                wait_time = reset_time - current_time

                if wait_time > 0:
                    self.logger.warning(
                        f"Rate limit exceeded. Reset in {wait_time} seconds at "
                        f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(reset_time))}"
                    )
                    raise RateLimitError(f"Rate limit exceeded. Wait {wait_time} seconds.")

    def _make_request(
        self,
        method: str,
        url: str,
        operation: str,
        **kwargs: Any
    ) -> requests.Response:
        """
        Make HTTP request with retry logic and exponential backoff.

        Args:
            method: HTTP method (GET, DELETE, etc.)
            url: Full URL to request
            operation: Description of operation for logging
            **kwargs: Additional arguments to pass to requests

        Returns:
            Response object

        Raises:
            AuthenticationError: If authentication fails
            RateLimitError: If rate limit exceeded
            requests.RequestException: For other request failures
        """
        self._apply_delay(operation)

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                response = self.session.request(method, url, **kwargs)

                # Check authentication
                if response.status_code == 401:
                    raise AuthenticationError("Invalid GitHub token. Check GITHUB_TOKEN.")

                # Handle rate limiting
                self._handle_rate_limit(response)

                # Return successful response
                if response.status_code < 500:
                    return response

                # Server error - retry with backoff
                if attempt < MAX_RETRIES:
                    wait_time = BACKOFF_FACTOR ** attempt
                    self.logger.warning(
                        f"Server error ({response.status_code}). "
                        f"Retrying in {wait_time}s (attempt {attempt}/{MAX_RETRIES})"
                    )
                    time.sleep(wait_time)
                else:
                    response.raise_for_status()

            except requests.RequestException as e:
                if attempt < MAX_RETRIES:
                    wait_time = BACKOFF_FACTOR ** attempt
                    self.logger.warning(
                        f"Request failed: {e}. "
                        f"Retrying in {wait_time}s (attempt {attempt}/{MAX_RETRIES})"
                    )
                    time.sleep(wait_time)
                else:
                    raise

        # Should not reach here, but just in case
        raise requests.RequestException(f"Failed after {MAX_RETRIES} retries")

    def _paginate(
        self,
        url: str,
        operation: str,
        params: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Handle pagination for GitHub API responses.

        Args:
            url: API endpoint URL
            operation: Description of operation for logging
            params: Query parameters

        Returns:
            List of all items from all pages
        """
        if params is None:
            params = {}

        params["per_page"] = DEFAULT_PER_PAGE
        all_items: List[Dict[str, Any]] = []

        while url:
            response = self._make_request("GET", url, operation, params=params)
            response.raise_for_status()

            items = response.json()
            if isinstance(items, list):
                all_items.extend(items)
            else:
                # Single item response
                all_items.append(items)
                break

            # Get next page URL from Link header
            link_header = response.headers.get("Link", "")
            url = self._parse_next_link(link_header)
            params = {}  # Parameters are in the next URL

        return all_items

    @staticmethod
    def _parse_next_link(link_header: str) -> Optional[str]:
        """
        Parse the 'next' URL from GitHub's Link header.

        Args:
            link_header: Value of the Link response header

        Returns:
            Next page URL or None if no next page
        """
        if not link_header:
            return None

        links = link_header.split(", ")
        for link in links:
            parts = link.split("; ")
            if len(parts) == 2 and parts[1] == 'rel="next"':
                return parts[0].strip("<>")

        return None

    def get_repositories(
        self,
        org: str,
        repo_filter: Optional[Set[str]] = None,
        visibility: str = "all"
    ) -> List[Dict[str, Any]]:
        """
        Get repositories for an organization.

        Args:
            org: Organization name
            repo_filter: Set of repository names to filter (None for all)
            visibility: Repository visibility filter (all, public, private, internal)

        Returns:
            List of repository data dictionaries
        """
        url = f"{GITHUB_API_BASE}/orgs/{org}/repos"
        params = {"type": visibility}

        self.logger.info(f"Fetching repositories for organization: {org}")
        repos = self._paginate(url, f"listing {org} repositories", params)

        if repo_filter:
            repos = [r for r in repos if r["name"] in repo_filter]
            self.logger.info(f"Filtered to {len(repos)} specified repositories")
        else:
            self.logger.info(f"Found {len(repos)} repositories")

        return repos

    def get_collaborators(self, owner: str, repo: str) -> List[Dict[str, Any]]:
        """
        Get direct collaborators for a repository (excludes team/org-based access).

        This only returns users with "direct access" - those explicitly added
        as individual collaborators, not users who have access through team
        membership or organization-level permissions.

        Args:
            owner: Repository owner
            repo: Repository name

        Returns:
            List of direct collaborator data dictionaries
        """
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/collaborators"
        params = {"affiliation": "direct"}  # Only direct collaborators, not team/org members
        self.logger.debug(f"Fetching direct collaborators for {owner}/{repo}")

        try:
            collaborators = self._paginate(
                url,
                f"listing {owner}/{repo} direct collaborators",
                params=params
            )
            self.logger.debug(f"Found {len(collaborators)} direct collaborators in {owner}/{repo}")
            return collaborators
        except requests.RequestException as e:
            self.logger.error(f"Failed to fetch collaborators for {owner}/{repo}: {e}")
            return []

    def get_permission(self, owner: str, repo: str, username: str) -> Optional[str]:
        """
        Get permission level for a collaborator.

        Args:
            owner: Repository owner
            repo: Repository name
            username: Collaborator username

        Returns:
            Permission level (admin, write, read, etc.) or None on error
        """
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/collaborators/{username}/permission"
        self.logger.debug(f"Checking permission for {username} on {owner}/{repo}")

        try:
            response = self._make_request(
                "GET",
                url,
                f"checking permission for {username} on {owner}/{repo}"
            )
            response.raise_for_status()
            return response.json().get("permission")
        except requests.RequestException as e:
            self.logger.error(f"Failed to get permission for {username}: {e}")
            return None

    def remove_collaborator(self, owner: str, repo: str, username: str) -> bool:
        """
        Remove a collaborator from a repository.

        Args:
            owner: Repository owner
            repo: Repository name
            username: Collaborator username

        Returns:
            True if removal successful, False otherwise
        """
        url = f"{GITHUB_API_BASE}/repos/{owner}/{repo}/collaborators/{username}"
        self.logger.debug(f"Removing {username} from {owner}/{repo}")

        try:
            response = self._make_request(
                "DELETE",
                url,
                f"removing {username} from {owner}/{repo}"
            )

            if response.status_code == 204:
                self.logger.info(f"Successfully removed {username} from {owner}/{repo}")
                return True
            elif response.status_code == 404:
                self.logger.warning(
                    f"Collaborator {username} not found on {owner}/{repo} "
                    "(may have been already removed)"
                )
                return True  # Consider this a success
            else:
                self.logger.error(
                    f"Failed to remove {username} from {owner}/{repo}: "
                    f"HTTP {response.status_code}"
                )
                return False
        except requests.RequestException as e:
            self.logger.error(f"Error removing {username} from {owner}/{repo}: {e}")
            return False


class CollaboratorManager:
    """Manages collaborator cleanup operations."""

    def __init__(
        self,
        api_client: GitHubAPIClient,
        allowed_users: Set[str],
        dry_run: bool = True,
        verbose: bool = False
    ):
        """
        Initialize collaborator manager.

        Args:
            api_client: GitHub API client instance
            allowed_users: Set of authorized usernames
            dry_run: If True, don't actually remove collaborators
            verbose: Enable verbose logging
        """
        self.api = api_client
        self.allowed_users = allowed_users
        self.dry_run = dry_run
        self.verbose = verbose
        self.logger = logging.getLogger(__name__)

    def process_repository(
        self,
        repo: Dict[str, Any],
        confirm_removals: bool = True
    ) -> RepositoryResult:
        """
        Process a single repository to find and remove unauthorized direct collaborators.

        Only processes users with "direct access" (individually added). Users who
        have access through team membership or organization permissions are not affected.

        Args:
            repo: Repository data dictionary
            confirm_removals: If True, prompt for confirmation before removals

        Returns:
            RepositoryResult with processing details
        """
        repo_name = repo["name"]
        owner = repo["owner"]["login"]
        visibility = repo.get("visibility", "unknown")

        self.logger.info(f"Processing repository: {repo_name} ({visibility})")
        self.logger.info(f"  (Note: Only checking direct collaborators, not team/org access)")

        collaborators_info: List[CollaboratorInfo] = []
        unauthorized_count = 0
        authorized_count = 0
        error_count = 0

        # Get direct collaborators only (not team/org members)
        collaborators = self.api.get_collaborators(owner, repo_name)

        for collab in collaborators:
            username = collab["login"]
            is_authorized = username in self.allowed_users

            # Get detailed permission
            permission = self.api.get_permission(owner, repo_name, username)

            if permission is None:
                error_count += 1
                collaborators_info.append(CollaboratorInfo(
                    username=username,
                    permission="unknown",
                    repo_name=repo_name,
                    is_authorized=is_authorized,
                    error="Failed to fetch permission"
                ))
                continue

            collab_info = CollaboratorInfo(
                username=username,
                permission=permission,
                repo_name=repo_name,
                is_authorized=is_authorized
            )

            if is_authorized:
                authorized_count += 1
                self.logger.debug(f"  Authorized: {username} ({permission})")
            else:
                unauthorized_count += 1
                self.logger.warning(f"  UNAUTHORIZED: {username} ({permission})")

                if not self.dry_run:
                    # Confirm removal if requested
                    if confirm_removals:
                        response = input(
                            f"Remove {username} from {repo_name}? [y/N]: "
                        ).strip().lower()
                        if response != 'y':
                            collab_info.removal_status = "skipped"
                            self.logger.info(f"  Skipped removal of {username}")
                            collaborators_info.append(collab_info)
                            continue

                    # Attempt removal
                    success = self.api.remove_collaborator(owner, repo_name, username)
                    if success:
                        collab_info.removal_status = "removed"
                    else:
                        collab_info.removal_status = "failed"
                        collab_info.error = "Removal API call failed"
                else:
                    collab_info.removal_status = "would_remove"

            collaborators_info.append(collab_info)

        return RepositoryResult(
            name=repo_name,
            visibility=visibility,
            unauthorized_count=unauthorized_count,
            authorized_count=authorized_count,
            error_count=error_count,
            collaborators=collaborators_info
        )


def load_allowed_users(file_path: Path) -> Set[str]:
    """
    Load allowed usernames from a file.

    Args:
        file_path: Path to the allowed users file

    Returns:
        Set of allowed usernames

    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file is empty
    """
    logger = logging.getLogger(__name__)

    if not file_path.exists():
        raise FileNotFoundError(f"Allowed users file not found: {file_path}")

    allowed_users: Set[str] = set()

    with open(file_path, "r") as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()

            # Skip empty lines and comments
            if not line or line.startswith("#"):
                continue

            # Extract username (handle whitespace)
            username = line.split()[0]

            if username:
                allowed_users.add(username)
                logger.debug(f"Loaded allowed user: {username}")

    if not allowed_users:
        raise ValueError(f"No allowed users found in {file_path}")

    logger.info(f"Loaded {len(allowed_users)} allowed users from {file_path}")
    return allowed_users


def setup_logging(verbose: bool = False) -> None:
    """
    Configure logging for the application.

    Args:
        verbose: Enable verbose (DEBUG) logging
    """
    level = logging.DEBUG if verbose else logging.INFO
    format_str = "%(asctime)s - %(levelname)s - %(message)s"

    logging.basicConfig(
        level=level,
        format=format_str,
        datefmt="%Y-%m-%d %H:%M:%S"
    )


def save_report(report: SummaryReport, output_file: Path) -> None:
    """
    Save detailed JSON report to file.

    Args:
        report: Summary report to save
        output_file: Output file path
    """
    logger = logging.getLogger(__name__)

    # Convert dataclasses to dictionaries
    report_dict = asdict(report)

    with open(output_file, "w") as f:
        json.dump(report_dict, f, indent=2)

    logger.info(f"Report saved to: {output_file}")


def print_summary(report: SummaryReport, dry_run: bool) -> None:
    """
    Print human-readable summary to console.

    Args:
        report: Summary report
        dry_run: Whether this was a dry run
    """
    mode = "DRY RUN" if dry_run else "LIVE RUN"
    print(f"\n{'=' * 70}")
    print(f"GITHUB COLLABORATOR CLEANUP SUMMARY ({mode})")
    print(f"{'=' * 70}\n")

    print(f"Repositories processed: {report.total_repos_processed}")
    print(f"Repositories with errors: {report.total_repos_with_errors}")
    print(f"Total collaborators checked: {report.total_collaborators_checked}")
    print(f"Unauthorized collaborators found: {report.total_unauthorized_found}")

    if not dry_run:
        print(f"Successfully removed: {report.total_removed}")
        print(f"Removal failures: {report.total_removal_failures}")
    else:
        print(f"Would remove: {report.total_unauthorized_found}")

    print(f"\n{'=' * 70}")
    print("PER-REPOSITORY DETAILS")
    print(f"{'=' * 70}\n")

    for repo_result in report.repositories:
        print(f"\nRepository: {repo_result.name} ({repo_result.visibility})")
        print(f"  Authorized: {repo_result.authorized_count}")
        print(f"  Unauthorized: {repo_result.unauthorized_count}")

        if repo_result.error_count > 0:
            print(f"  Errors: {repo_result.error_count}")

        # Show unauthorized collaborators
        unauthorized = [c for c in repo_result.collaborators if not c.is_authorized]
        if unauthorized:
            print("  Unauthorized collaborators:")
            for collab in unauthorized:
                status = collab.removal_status or "pending"
                print(f"    - {collab.username} ({collab.permission}) -> {status}")
                if collab.error:
                    print(f"      Error: {collab.error}")

    print(f"\n{'=' * 70}\n")


def parse_arguments() -> argparse.Namespace:
    """
    Parse command-line arguments.

    Returns:
        Parsed arguments namespace
    """
    parser = argparse.ArgumentParser(
        description="""Clean up unauthorized DIRECT collaborators from GitHub organization repositories.

This tool only processes users with "direct access" (individually added to repositories).
Users who have access through team membership or organization-level permissions are NOT affected.""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Dry run (default) with verbose output
  %(prog)s --org myorg --allowed-file allowed.txt -v

  # Apply changes with custom delay
  %(prog)s --org myorg --allowed-file allowed.txt --delay 1.0 --apply --yes

  # Filter specific repos, private only
  %(prog)s --org myorg --allowed-file allowed.txt --repos repo1,repo2 --visibility private

  # Generate JSON report
  %(prog)s --org myorg --allowed-file allowed.txt --output report.json

Environment Variables:
  GITHUB_TOKEN    GitHub personal access token (required if --token not provided)
        """
    )

    # Required arguments
    parser.add_argument(
        "--org",
        required=True,
        help="GitHub organization name (required)"
    )

    parser.add_argument(
        "--allowed-file",
        type=Path,
        required=True,
        help="Path to file containing allowed usernames (one per line, # for comments)"
    )

    # Authentication
    parser.add_argument(
        "--token",
        help="GitHub personal access token (default: GITHUB_TOKEN env var)"
    )

    # Filtering options
    parser.add_argument(
        "--repos",
        help="Comma-separated list of repository names to process (default: all repos)"
    )

    parser.add_argument(
        "--visibility",
        choices=["all", "public", "private", "internal"],
        default="all",
        help="Filter repositories by visibility (default: all)"
    )

    # Rate limiting
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY,
        help=f"Delay in seconds between API calls (default: {DEFAULT_DELAY})"
    )

    # Operation mode
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually remove collaborators (default: dry-run mode)"
    )

    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip confirmation prompts (use with caution)"
    )

    # Output options
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )

    parser.add_argument(
        "--output",
        type=Path,
        help="Save detailed JSON report to file"
    )

    return parser.parse_args()


def main() -> int:
    """
    Main entry point for the script.

    Returns:
        Exit code (0=success, 1=error, 2=auth error)
    """
    args = parse_arguments()
    setup_logging(args.verbose)
    logger = logging.getLogger(__name__)

    try:
        # Get GitHub token
        token = args.token or os.environ.get("GITHUB_TOKEN")
        if not token:
            logger.error(
                "GitHub token not provided. Set GITHUB_TOKEN environment variable "
                "or use --token argument."
            )
            return EXIT_AUTH_ERROR

        # Load allowed users
        try:
            allowed_users = load_allowed_users(args.allowed_file)
        except (FileNotFoundError, ValueError) as e:
            logger.error(f"Failed to load allowed users: {e}")
            return EXIT_ERROR

        # Parse repository filter
        repo_filter: Optional[Set[str]] = None
        if args.repos:
            repo_filter = {r.strip() for r in args.repos.split(",")}
            logger.info(f"Filtering to {len(repo_filter)} repositories")

        # Initialize API client
        api_client = GitHubAPIClient(
            token=token,
            delay=args.delay,
            verbose=args.verbose
        )

        # Initialize collaborator manager
        manager = CollaboratorManager(
            api_client=api_client,
            allowed_users=allowed_users,
            dry_run=not args.apply,
            verbose=args.verbose
        )

        # Show configuration
        mode = "LIVE RUN - WILL REMOVE COLLABORATORS" if args.apply else "DRY RUN - NO CHANGES"
        logger.info(f"\n{'=' * 70}")
        logger.info(f"GitHub Collaborator Cleanup Tool")
        logger.info(f"Mode: {mode}")
        logger.info(f"Organization: {args.org}")
        logger.info(f"Visibility filter: {args.visibility}")
        logger.info(f"Allowed users: {len(allowed_users)}")
        logger.info(f"API delay: {args.delay}s")
        logger.info(f"{'=' * 70}\n")

        # Final confirmation for live run
        if args.apply and not args.yes:
            response = input(
                "WARNING: This will remove unauthorized collaborators. Continue? [y/N]: "
            ).strip().lower()
            if response != 'y':
                logger.info("Operation cancelled by user.")
                return EXIT_SUCCESS

        # Get repositories
        repos = api_client.get_repositories(
            org=args.org,
            repo_filter=repo_filter,
            visibility=args.visibility
        )

        if not repos:
            logger.warning("No repositories found matching criteria.")
            return EXIT_SUCCESS

        # Process each repository
        results: List[RepositoryResult] = []
        repos_with_errors = 0

        for repo in repos:
            try:
                result = manager.process_repository(
                    repo,
                    confirm_removals=(not args.yes and args.apply)
                )
                results.append(result)

                if result.error_count > 0:
                    repos_with_errors += 1

            except Exception as e:
                logger.error(f"Failed to process repository {repo['name']}: {e}")
                repos_with_errors += 1

        # Calculate summary statistics
        total_collaborators = sum(len(r.collaborators) for r in results)
        total_unauthorized = sum(r.unauthorized_count for r in results)
        total_removed = sum(
            len([c for c in r.collaborators if c.removal_status == "removed"])
            for r in results
        )
        total_failures = sum(
            len([c for c in r.collaborators if c.removal_status == "failed"])
            for r in results
        )

        # Create summary report
        summary = SummaryReport(
            total_repos_processed=len(results),
            total_repos_with_errors=repos_with_errors,
            total_collaborators_checked=total_collaborators,
            total_unauthorized_found=total_unauthorized,
            total_removed=total_removed,
            total_removal_failures=total_failures,
            repositories=results
        )

        # Print summary
        print_summary(summary, dry_run=not args.apply)

        # Save JSON report if requested
        if args.output:
            save_report(summary, args.output)

        # Return success
        return EXIT_SUCCESS

    except AuthenticationError as e:
        logger.error(f"Authentication error: {e}")
        return EXIT_AUTH_ERROR

    except RateLimitError as e:
        logger.error(f"Rate limit error: {e}")
        return EXIT_ERROR

    except KeyboardInterrupt:
        logger.warning("\nOperation cancelled by user.")
        return EXIT_ERROR

    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
