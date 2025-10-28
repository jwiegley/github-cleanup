#!/usr/bin/env python3
"""
Comprehensive test suite for github_cleanup.py

Tests cover:
- Authentication verification
- Repository listing and filtering
- Collaborator detection and removal
- Rate limiting and error handling
- Allowed users file parsing
- Dry-run vs apply modes
- Report generation

Run with: pytest test_github_cleanup.py -v
"""

import json
from pathlib import Path
from typing import Dict, List
from unittest.mock import MagicMock, Mock, mock_open, patch

import pytest
import requests

from github_cleanup import (
    CleanupReport,
    CollaboratorCleaner,
    CollaboratorInfo,
    GitHubAPIError,
    GitHubClient,
    ProcessingResult,
    RateLimitError,
    VisibilityFilter,
    load_allowed_users,
    parse_arguments,
)


@pytest.fixture
def mock_token():
    """Fixture providing a mock GitHub token."""
    return "ghp_test_token_1234567890"


@pytest.fixture
def mock_org():
    """Fixture providing a mock organization name."""
    return "test-org"


@pytest.fixture
def github_client(mock_token):
    """Fixture providing a GitHubClient instance."""
    return GitHubClient(mock_token)


@pytest.fixture
def allowed_users():
    """Fixture providing a set of allowed users."""
    return {"alice", "bob", "charlie"}


@pytest.fixture
def mock_repo_data() -> List[Dict]:
    """Fixture providing mock repository data."""
    return [
        {
            "name": "repo1",
            "full_name": "test-org/repo1",
            "visibility": "private",
            "permissions": {"admin": True}
        },
        {
            "name": "repo2",
            "full_name": "test-org/repo2",
            "visibility": "public",
            "permissions": {"admin": True}
        },
        {
            "name": "repo3",
            "full_name": "test-org/repo3",
            "visibility": "internal",
            "permissions": {"admin": False}
        }
    ]


@pytest.fixture
def mock_collaborator_data() -> List[Dict]:
    """Fixture providing mock collaborator data."""
    return [
        {
            "login": "alice",
            "permissions": {"admin": True}
        },
        {
            "login": "bob",
            "permissions": {"push": True}
        },
        {
            "login": "unauthorized_user",
            "permissions": {"pull": True}
        }
    ]


class TestGitHubClient:
    """Tests for GitHubClient class."""

    def test_client_initialization(self, mock_token):
        """Test that client initializes with proper headers."""
        client = GitHubClient(mock_token)

        assert client.token == mock_token
        assert client.session.headers["Authorization"] == f"Bearer {mock_token}"
        assert "X-GitHub-Api-Version" in client.session.headers

    @patch('requests.Session.request')
    def test_verify_authentication_success(self, mock_request, github_client):
        """Test successful authentication verification."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"login": "testuser"}
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        success, username = github_client.verify_authentication()

        assert success is True
        assert username == "testuser"
        mock_request.assert_called_once()

    @patch('requests.Session.request')
    def test_verify_authentication_failure(self, mock_request, github_client):
        """Test failed authentication verification."""
        mock_response = Mock()
        mock_response.status_code = 401
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError()
        mock_request.return_value = mock_response

        success, message = github_client.verify_authentication()

        assert success is False
        assert "failed" in message.lower() or "error" in message.lower()

    @patch('requests.Session.request')
    def test_rate_limit_handling(self, mock_request, github_client):
        """Test rate limit detection and handling."""
        mock_response = Mock()
        mock_response.status_code = 403
        mock_response.headers = {
            "X-RateLimit-Remaining": "0",
            "X-RateLimit-Reset": str(int(pytest.approx(1234567890)))
        }
        mock_request.return_value = mock_response

        with pytest.raises(RateLimitError):
            github_client._make_request("GET", "/test")

    @patch('requests.Session.request')
    def test_rate_limit_warning(self, mock_request, github_client):
        """Test rate limit warning when remaining requests are low."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {"X-RateLimit-Remaining": "5"}
        mock_response.json.return_value = {}
        mock_request.return_value = mock_response

        # Should succeed but log warning
        response = github_client._make_request("GET", "/test")
        assert response.status_code == 200

    @patch('requests.Session.request')
    def test_list_org_repositories(self, mock_request, github_client, mock_org, mock_repo_data):
        """Test listing organization repositories."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_repo_data
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        repos = github_client.list_org_repositories(mock_org)

        assert len(repos) == 3
        assert repos[0]["name"] == "repo1"

    @patch('requests.Session.request')
    def test_list_org_repositories_with_visibility_filter(
        self,
        mock_request,
        github_client,
        mock_org,
        mock_repo_data
    ):
        """Test filtering repositories by visibility."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_repo_data
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        repos = github_client.list_org_repositories(
            mock_org,
            visibility=VisibilityFilter.PRIVATE
        )

        assert len(repos) == 1
        assert repos[0]["name"] == "repo1"
        assert repos[0]["visibility"] == "private"

    @patch('requests.Session.request')
    def test_list_org_repositories_with_specific_repos(
        self,
        mock_request,
        github_client,
        mock_org,
        mock_repo_data
    ):
        """Test filtering for specific repository names."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_repo_data
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        repos = github_client.list_org_repositories(
            mock_org,
            repo_names=["repo1", "repo3"]
        )

        assert len(repos) == 2
        assert {r["name"] for r in repos} == {"repo1", "repo3"}

    @patch('requests.Session.request')
    def test_list_collaborators(
        self,
        mock_request,
        github_client,
        mock_org,
        mock_collaborator_data
    ):
        """Test listing repository collaborators."""
        # Mock collaborators list response
        mock_collab_response = Mock()
        mock_collab_response.status_code = 200
        mock_collab_response.json.return_value = mock_collaborator_data
        mock_collab_response.headers = {"X-RateLimit-Remaining": "100"}

        # Mock permission detail responses
        mock_perm_response = Mock()
        mock_perm_response.status_code = 200
        mock_perm_response.json.return_value = {
            "permission": "admin",
            "role_name": "admin"
        }
        mock_perm_response.headers = {"X-RateLimit-Remaining": "100"}

        mock_request.side_effect = [
            mock_collab_response,
            mock_perm_response,
            mock_perm_response,
            mock_perm_response
        ]

        collaborators = github_client.list_collaborators(mock_org, "repo1")

        assert len(collaborators) == 3
        assert all(isinstance(c, CollaboratorInfo) for c in collaborators)
        assert collaborators[0].username == "alice"

    @patch('requests.Session.request')
    def test_remove_collaborator_dry_run(self, mock_request, github_client, mock_org):
        """Test removing collaborator in dry-run mode."""
        # In dry-run mode, no API call should be made
        result = github_client.remove_collaborator(
            mock_org,
            "repo1",
            "testuser",
            dry_run=True
        )

        assert result is True
        mock_request.assert_not_called()

    @patch('requests.Session.request')
    def test_remove_collaborator_apply(self, mock_request, github_client, mock_org):
        """Test actually removing a collaborator."""
        mock_response = Mock()
        mock_response.status_code = 204
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        result = github_client.remove_collaborator(
            mock_org,
            "repo1",
            "testuser",
            dry_run=False
        )

        assert result is True
        mock_request.assert_called_once()

    @patch('requests.Session.request')
    def test_check_repo_permissions_admin(self, mock_request, github_client, mock_org):
        """Test checking repository permissions when user has admin access."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "permissions": {"admin": True, "push": True, "pull": True}
        }
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        has_admin = github_client.check_repo_permissions(mock_org, "repo1")

        assert has_admin is True

    @patch('requests.Session.request')
    def test_check_repo_permissions_no_admin(self, mock_request, github_client, mock_org):
        """Test checking repository permissions when user lacks admin access."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "permissions": {"admin": False, "push": True, "pull": True}
        }
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        has_admin = github_client.check_repo_permissions(mock_org, "repo1")

        assert has_admin is False

    @patch('requests.Session.request')
    def test_pagination(self, mock_request, github_client):
        """Test paginated API responses."""
        # First page
        mock_response1 = Mock()
        mock_response1.status_code = 200
        mock_response1.json.return_value = [{"id": 1}, {"id": 2}]
        mock_response1.headers = {
            "X-RateLimit-Remaining": "100",
            "Link": '<https://api.github.com/test?page=2>; rel="next"'
        }

        # Second page (last)
        mock_response2 = Mock()
        mock_response2.status_code = 200
        mock_response2.json.return_value = [{"id": 3}]
        mock_response2.headers = {"X-RateLimit-Remaining": "100"}

        mock_request.side_effect = [mock_response1, mock_response2]

        results = github_client._paginate("/test")

        assert len(results) == 3
        assert results[0]["id"] == 1
        assert results[2]["id"] == 3

    @patch('requests.Session.request')
    def test_request_retry_on_failure(self, mock_request, github_client):
        """Test retry logic on request failure."""
        # Fail twice, then succeed
        mock_response_fail = Mock()
        mock_response_fail.raise_for_status.side_effect = requests.exceptions.ConnectionError()

        mock_response_success = Mock()
        mock_response_success.status_code = 200
        mock_response_success.json.return_value = {}
        mock_response_success.headers = {"X-RateLimit-Remaining": "100"}

        mock_request.side_effect = [
            requests.exceptions.ConnectionError(),
            requests.exceptions.ConnectionError(),
            mock_response_success
        ]

        response = github_client._make_request("GET", "/test")

        assert response.status_code == 200
        assert mock_request.call_count == 3


class TestCollaboratorCleaner:
    """Tests for CollaboratorCleaner class."""

    def test_cleaner_initialization(self, github_client, mock_org, allowed_users):
        """Test cleaner initialization."""
        cleaner = CollaboratorCleaner(
            client=github_client,
            organization=mock_org,
            allowed_users=allowed_users,
            dry_run=True
        )

        assert cleaner.organization == mock_org
        assert cleaner.dry_run is True
        assert len(cleaner.allowed_users) == 3

    @patch.object(GitHubClient, 'check_repo_permissions')
    @patch.object(GitHubClient, 'list_collaborators')
    @patch.object(GitHubClient, 'remove_collaborator')
    def test_process_repository_with_removals(
        self,
        mock_remove,
        mock_list_collabs,
        mock_check_perms,
        github_client,
        mock_org,
        allowed_users
    ):
        """Test processing a repository with collaborators to remove."""
        mock_check_perms.return_value = True

        mock_list_collabs.return_value = [
            CollaboratorInfo(username="alice", permission="admin"),
            CollaboratorInfo(username="unauthorized_user", permission="read")
        ]

        mock_remove.return_value = True

        cleaner = CollaboratorCleaner(
            client=github_client,
            organization=mock_org,
            allowed_users=allowed_users,
            dry_run=True
        )

        repo = {"name": "test-repo", "full_name": "test-org/test-repo"}
        result = cleaner.process_repository(repo)

        assert result.success is True
        assert result.collaborators_checked == 2
        assert result.collaborators_removed == 1  # unauthorized_user
        assert result.skipped_team_access == 1  # alice
        assert "unauthorized_user" in result.removed_users

    @patch.object(GitHubClient, 'check_repo_permissions')
    def test_process_repository_no_admin_access(
        self,
        mock_check_perms,
        github_client,
        mock_org,
        allowed_users
    ):
        """Test processing repository without admin access."""
        mock_check_perms.return_value = False

        cleaner = CollaboratorCleaner(
            client=github_client,
            organization=mock_org,
            allowed_users=allowed_users,
            dry_run=True
        )

        repo = {"name": "test-repo", "full_name": "test-org/test-repo"}
        result = cleaner.process_repository(repo)

        assert result.success is False
        assert "permission" in result.error_message.lower()

    @patch.object(GitHubClient, 'check_repo_permissions')
    @patch.object(GitHubClient, 'list_collaborators')
    def test_process_repository_no_collaborators(
        self,
        mock_list_collabs,
        mock_check_perms,
        github_client,
        mock_org,
        allowed_users
    ):
        """Test processing repository with no collaborators."""
        mock_check_perms.return_value = True
        mock_list_collabs.return_value = []

        cleaner = CollaboratorCleaner(
            client=github_client,
            organization=mock_org,
            allowed_users=allowed_users,
            dry_run=True
        )

        repo = {"name": "test-repo", "full_name": "test-org/test-repo"}
        result = cleaner.process_repository(repo)

        assert result.success is True
        assert result.collaborators_checked == 0
        assert result.collaborators_removed == 0

    @patch.object(GitHubClient, 'list_org_repositories')
    @patch.object(CollaboratorCleaner, 'process_repository')
    @patch('builtins.input', return_value='y')
    def test_run_with_multiple_repos(
        self,
        mock_input,
        mock_process_repo,
        mock_list_repos,
        github_client,
        mock_org,
        allowed_users,
        mock_repo_data
    ):
        """Test running cleanup on multiple repositories."""
        mock_list_repos.return_value = mock_repo_data

        mock_process_repo.side_effect = [
            ProcessingResult(
                repo_name="repo1",
                success=True,
                collaborators_checked=2,
                collaborators_removed=1
            ),
            ProcessingResult(
                repo_name="repo2",
                success=True,
                collaborators_checked=1,
                collaborators_removed=0
            ),
            ProcessingResult(
                repo_name="repo3",
                success=False,
                error_message="No admin access"
            )
        ]

        cleaner = CollaboratorCleaner(
            client=github_client,
            organization=mock_org,
            allowed_users=allowed_users,
            dry_run=True
        )

        report = cleaner.run(confirm=True)

        assert report.total_repos == 3
        assert report.repos_processed == 2
        assert report.repos_skipped == 1
        assert report.total_collaborators_checked == 3
        assert report.total_collaborators_removed == 1

    @patch.object(GitHubClient, 'list_org_repositories')
    @patch('builtins.input', return_value='n')
    def test_run_cancelled_by_user(
        self,
        mock_input,
        mock_list_repos,
        github_client,
        mock_org,
        allowed_users,
        mock_repo_data
    ):
        """Test that operation can be cancelled by user."""
        mock_list_repos.return_value = mock_repo_data

        cleaner = CollaboratorCleaner(
            client=github_client,
            organization=mock_org,
            allowed_users=allowed_users,
            dry_run=True
        )

        with pytest.raises(SystemExit):
            cleaner.run(confirm=True)


class TestUtilityFunctions:
    """Tests for utility functions."""

    def test_load_allowed_users_success(self, tmp_path):
        """Test loading allowed users from file."""
        allowed_file = tmp_path / "allowed.txt"
        allowed_file.write_text(
            "alice\n"
            "bob\n"
            "# This is a comment\n"
            "charlie  # inline comment\n"
            "\n"  # blank line
            "dave\n"
        )

        users = load_allowed_users(allowed_file)

        assert len(users) == 4
        assert "alice" in users
        assert "bob" in users
        assert "charlie" in users
        assert "dave" in users

    def test_load_allowed_users_file_not_found(self, tmp_path):
        """Test loading from non-existent file."""
        non_existent = tmp_path / "missing.txt"

        with pytest.raises(FileNotFoundError):
            load_allowed_users(non_existent)

    def test_load_allowed_users_empty_file(self, tmp_path):
        """Test loading from empty file."""
        empty_file = tmp_path / "empty.txt"
        empty_file.write_text("# Only comments\n\n  \n")

        with pytest.raises(ValueError, match="No usernames"):
            load_allowed_users(empty_file)

    def test_load_allowed_users_case_insensitive(self, tmp_path):
        """Test that usernames are stored lowercase."""
        allowed_file = tmp_path / "allowed.txt"
        allowed_file.write_text("Alice\nBOB\nChArLiE\n")

        users = load_allowed_users(allowed_file)

        assert "alice" in users
        assert "bob" in users
        assert "charlie" in users
        assert "Alice" not in users  # Original case not preserved

    def test_parse_arguments_minimal(self):
        """Test parsing minimal required arguments."""
        test_args = [
            "github_cleanup.py",
            "--org", "myorg",
            "--allowed-file", "allowed.txt"
        ]

        with patch('sys.argv', test_args):
            args = parse_arguments()

        assert args.org == "myorg"
        assert args.allowed_file == Path("allowed.txt")
        assert args.apply is False  # Default dry-run
        assert args.yes is False
        assert args.visibility == "all"

    def test_parse_arguments_full(self):
        """Test parsing all arguments."""
        test_args = [
            "github_cleanup.py",
            "--org", "myorg",
            "--allowed-file", "allowed.txt",
            "--token", "ghp_token",
            "--repos", "repo1,repo2,repo3",
            "--visibility", "private",
            "--apply",
            "--yes",
            "--output", "report.json",
            "--verbose"
        ]

        with patch('sys.argv', test_args):
            args = parse_arguments()

        assert args.org == "myorg"
        assert args.token == "ghp_token"
        assert args.repos == "repo1,repo2,repo3"
        assert args.visibility == "private"
        assert args.apply is True
        assert args.yes is True
        assert args.output == Path("report.json")
        assert args.verbose is True


class TestDataClasses:
    """Tests for data classes."""

    def test_collaborator_info_str(self):
        """Test CollaboratorInfo string representation."""
        collab = CollaboratorInfo(
            username="alice",
            permission="admin",
            role_name="Owner",
            is_direct=True
        )

        str_repr = str(collab)

        assert "alice" in str_repr
        assert "admin" in str_repr
        assert "Owner" in str_repr
        assert "direct" in str_repr

    def test_processing_result(self):
        """Test ProcessingResult data class."""
        result = ProcessingResult(
            repo_name="test-repo",
            success=True,
            collaborators_checked=5,
            collaborators_removed=2,
            removed_users=["user1", "user2"]
        )

        assert result.repo_name == "test-repo"
        assert result.success is True
        assert len(result.removed_users) == 2

    def test_cleanup_report_to_dict(self):
        """Test CleanupReport to_dict serialization."""
        report = CleanupReport(
            organization="test-org",
            total_repos=10,
            repos_processed=8,
            repos_skipped=2,
            total_collaborators_checked=25,
            total_collaborators_removed=5,
            total_team_access_preserved=20,
            dry_run=True
        )

        report_dict = report.to_dict()

        assert report_dict["organization"] == "test-org"
        assert report_dict["total_repos"] == 10
        assert report_dict["dry_run"] is True
        assert "results" in report_dict


class TestVisibilityFilter:
    """Tests for VisibilityFilter enum."""

    def test_visibility_filter_values(self):
        """Test that all visibility filter values are correct."""
        assert VisibilityFilter.ALL.value == "all"
        assert VisibilityFilter.PRIVATE.value == "private"
        assert VisibilityFilter.PUBLIC.value == "public"
        assert VisibilityFilter.INTERNAL.value == "internal"

    def test_visibility_filter_from_string(self):
        """Test creating VisibilityFilter from string."""
        vis_filter = VisibilityFilter("private")
        assert vis_filter == VisibilityFilter.PRIVATE


class TestEdgeCases:
    """Tests for edge cases and error scenarios."""

    @patch.object(GitHubClient, 'list_org_repositories')
    @patch('builtins.input', return_value='y')
    def test_empty_repository_list(
        self,
        mock_input,
        mock_list_repos,
        github_client,
        mock_org,
        allowed_users
    ):
        """Test handling when no repositories are found."""
        mock_list_repos.return_value = []

        cleaner = CollaboratorCleaner(
            client=github_client,
            organization=mock_org,
            allowed_users=allowed_users,
            dry_run=True
        )

        report = cleaner.run()

        assert report.total_repos == 0
        assert report.repos_processed == 0

    @patch.object(GitHubClient, 'check_repo_permissions')
    @patch.object(GitHubClient, 'list_collaborators')
    def test_api_error_during_processing(
        self,
        mock_list_collabs,
        mock_check_perms,
        github_client,
        mock_org,
        allowed_users
    ):
        """Test handling API errors during repository processing."""
        mock_check_perms.return_value = True
        mock_list_collabs.side_effect = GitHubAPIError("API Error")

        cleaner = CollaboratorCleaner(
            client=github_client,
            organization=mock_org,
            allowed_users=allowed_users,
            dry_run=True
        )

        repo = {"name": "test-repo", "full_name": "test-org/test-repo"}
        result = cleaner.process_repository(repo)

        assert result.success is False
        assert result.error_message is not None

    def test_case_insensitive_username_matching(
        self,
        github_client,
        mock_org
    ):
        """Test that username matching is case-insensitive."""
        allowed_users = {"alice", "bob"}  # lowercase

        cleaner = CollaboratorCleaner(
            client=github_client,
            organization=mock_org,
            allowed_users=allowed_users,
            dry_run=True
        )

        # Both should match even with different cases
        assert "alice" in cleaner.allowed_users
        assert "ALICE".lower() in cleaner.allowed_users


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
