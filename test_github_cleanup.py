#!/usr/bin/env python3
"""
Comprehensive test suite for github_cleanup.py

Tests cover:
- GitHubAPIClient initialization and request handling
- Rate limiting and error handling
- Repository listing and filtering
- Collaborator listing and permission checking
- Collaborator removal
- CollaboratorManager processing
- Allowed users file parsing
- Argument parsing
- Data classes

Run with: pytest test_github_cleanup.py -v
"""

from pathlib import Path
from typing import Dict, List
from unittest.mock import Mock, patch

import pytest
import requests

from github_cleanup import (
    AuthenticationError,
    CollaboratorInfo,
    CollaboratorManager,
    GitHubAPIClient,
    RateLimitError,
    RepositoryResult,
    SummaryReport,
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
def api_client(mock_token):
    """Fixture providing a GitHubAPIClient instance with no delay."""
    return GitHubAPIClient(mock_token, delay=0)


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
            "owner": {"login": "test-org"},
        },
        {
            "name": "repo2",
            "full_name": "test-org/repo2",
            "visibility": "public",
            "owner": {"login": "test-org"},
        },
        {
            "name": "repo3",
            "full_name": "test-org/repo3",
            "visibility": "internal",
            "owner": {"login": "test-org"},
        },
    ]


@pytest.fixture
def mock_collaborator_data() -> List[Dict]:
    """Fixture providing mock collaborator data."""
    return [
        {"login": "alice", "permissions": {"admin": True}},
        {"login": "bob", "permissions": {"push": True}},
        {"login": "unauthorized_user", "permissions": {"pull": True}},
    ]


class TestGitHubAPIClient:
    """Tests for GitHubAPIClient class."""

    def test_client_initialization(self, mock_token):
        """Test that client initializes with proper headers."""
        client = GitHubAPIClient(mock_token)

        assert client.token == mock_token
        assert client.session.headers["Authorization"] == f"token {mock_token}"
        assert client.session.headers["Accept"] == "application/vnd.github.v3+json"
        assert "User-Agent" in client.session.headers

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_rate_limit_handling(self, mock_request, mock_sleep, api_client):
        """Test rate limit detection and handling."""
        mock_response = Mock()
        mock_response.status_code = 403
        mock_response.headers = {
            "X-RateLimit-Remaining": "0",
            "X-RateLimit-Reset": "9999999999",
        }
        mock_request.return_value = mock_response

        with pytest.raises(RateLimitError):
            api_client._make_request("GET", "https://api.github.com/test", "test")

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_authentication_error(self, mock_request, mock_sleep, api_client):
        """Test authentication failure raises AuthenticationError."""
        mock_response = Mock()
        mock_response.status_code = 401
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        with pytest.raises(AuthenticationError):
            api_client._make_request("GET", "https://api.github.com/test", "test")

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_successful_request(self, mock_request, mock_sleep, api_client):
        """Test successful API request."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_response.json.return_value = {"data": "test"}
        mock_request.return_value = mock_response

        response = api_client._make_request(
            "GET", "https://api.github.com/test", "test"
        )
        assert response.status_code == 200

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_get_repositories(
        self, mock_request, mock_sleep, api_client, mock_org, mock_repo_data
    ):
        """Test listing organization repositories."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_repo_data
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        repos = api_client.get_repositories(mock_org)

        assert len(repos) == 3
        assert repos[0]["name"] == "repo1"

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_get_repositories_with_filter(
        self, mock_request, mock_sleep, api_client, mock_org, mock_repo_data
    ):
        """Test filtering repositories by name."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_repo_data
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        repos = api_client.get_repositories(
            mock_org, repo_filter={"repo1", "repo3"}
        )

        assert len(repos) == 2
        assert {r["name"] for r in repos} == {"repo1", "repo3"}

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_get_collaborators(
        self,
        mock_request,
        mock_sleep,
        api_client,
        mock_org,
        mock_collaborator_data,
    ):
        """Test listing repository collaborators."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_collaborator_data
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        collaborators = api_client.get_collaborators(mock_org, "repo1")

        assert len(collaborators) == 3
        assert collaborators[0]["login"] == "alice"

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_get_permission(self, mock_request, mock_sleep, api_client, mock_org):
        """Test getting collaborator permission level."""
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"permission": "admin"}
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        permission = api_client.get_permission(mock_org, "repo1", "alice")

        assert permission == "admin"

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_remove_collaborator_success(
        self, mock_request, mock_sleep, api_client, mock_org
    ):
        """Test successfully removing a collaborator."""
        mock_response = Mock()
        mock_response.status_code = 204
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        result = api_client.remove_collaborator(mock_org, "repo1", "testuser")

        assert result is True

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_remove_collaborator_not_found(
        self, mock_request, mock_sleep, api_client, mock_org
    ):
        """Test removing a collaborator that doesn't exist (still returns True)."""
        mock_response = Mock()
        mock_response.status_code = 404
        mock_response.headers = {"X-RateLimit-Remaining": "100"}
        mock_request.return_value = mock_response

        result = api_client.remove_collaborator(mock_org, "repo1", "testuser")

        assert result is True

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_remove_collaborator_failure(
        self, mock_request, mock_sleep, api_client, mock_org
    ):
        """Test failed collaborator removal."""
        mock_response = Mock()
        mock_response.status_code = 403
        mock_response.headers = {"X-RateLimit-Remaining": "50"}
        mock_request.return_value = mock_response

        result = api_client.remove_collaborator(mock_org, "repo1", "testuser")

        assert result is False

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_pagination(self, mock_request, mock_sleep, api_client):
        """Test paginated API responses."""
        # First page with Link header
        mock_response1 = Mock()
        mock_response1.status_code = 200
        mock_response1.json.return_value = [{"id": 1}, {"id": 2}]
        mock_response1.headers = {
            "X-RateLimit-Remaining": "100",
            "Link": '<https://api.github.com/test?page=2>; rel="next"',
        }

        # Second page (last)
        mock_response2 = Mock()
        mock_response2.status_code = 200
        mock_response2.json.return_value = [{"id": 3}]
        mock_response2.headers = {"X-RateLimit-Remaining": "100"}

        mock_request.side_effect = [mock_response1, mock_response2]

        results = api_client._paginate(
            "https://api.github.com/test", "test pagination"
        )

        assert len(results) == 3
        assert results[0]["id"] == 1
        assert results[2]["id"] == 3

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_request_retry_on_connection_error(
        self, mock_request, mock_sleep, api_client
    ):
        """Test retry logic on connection failure."""
        mock_response_success = Mock()
        mock_response_success.status_code = 200
        mock_response_success.json.return_value = {}
        mock_response_success.headers = {"X-RateLimit-Remaining": "100"}

        mock_request.side_effect = [
            requests.exceptions.ConnectionError(),
            requests.exceptions.ConnectionError(),
            mock_response_success,
        ]

        response = api_client._make_request(
            "GET", "https://api.github.com/test", "test"
        )

        assert response.status_code == 200
        assert mock_request.call_count == 3

    def test_parse_next_link_with_next(self):
        """Test parsing Link header with next page."""
        link = (
            '<https://api.github.com/test?page=2>; rel="next", '
            '<https://api.github.com/test?page=5>; rel="last"'
        )
        result = GitHubAPIClient._parse_next_link(link)
        assert result == "https://api.github.com/test?page=2"

    def test_parse_next_link_without_next(self):
        """Test parsing Link header without next page."""
        link = '<https://api.github.com/test?page=5>; rel="last"'
        result = GitHubAPIClient._parse_next_link(link)
        assert result is None

    def test_parse_next_link_empty(self):
        """Test parsing empty Link header."""
        result = GitHubAPIClient._parse_next_link("")
        assert result is None


class TestCollaboratorManager:
    """Tests for CollaboratorManager class."""

    def test_manager_initialization(self, api_client, allowed_users):
        """Test manager initialization."""
        manager = CollaboratorManager(
            api_client=api_client,
            allowed_users=allowed_users,
            dry_run=True,
        )

        assert manager.dry_run is True
        assert len(manager.allowed_users) == 3

    @patch.object(GitHubAPIClient, "get_permission")
    @patch.object(GitHubAPIClient, "get_collaborators")
    def test_process_repository_with_unauthorized(
        self,
        mock_get_collabs,
        mock_get_perm,
        api_client,
        allowed_users,
    ):
        """Test processing a repository with unauthorized collaborators."""
        mock_get_collabs.return_value = [
            {"login": "alice"},
            {"login": "unauthorized_user"},
        ]
        mock_get_perm.return_value = "read"

        manager = CollaboratorManager(
            api_client=api_client,
            allowed_users=allowed_users,
            dry_run=True,
        )

        repo = {"name": "test-repo", "owner": {"login": "test-org"}}
        result = manager.process_repository(repo)

        assert isinstance(result, RepositoryResult)
        assert result.name == "test-repo"
        assert result.authorized_count == 1  # alice
        assert result.unauthorized_count == 1  # unauthorized_user

    @patch.object(GitHubAPIClient, "get_collaborators")
    def test_process_repository_no_collaborators(
        self,
        mock_get_collabs,
        api_client,
        allowed_users,
    ):
        """Test processing repository with no collaborators."""
        mock_get_collabs.return_value = []

        manager = CollaboratorManager(
            api_client=api_client,
            allowed_users=allowed_users,
            dry_run=True,
        )

        repo = {"name": "test-repo", "owner": {"login": "test-org"}}
        result = manager.process_repository(repo)

        assert result.authorized_count == 0
        assert result.unauthorized_count == 0
        assert result.error_count == 0

    @patch.object(GitHubAPIClient, "remove_collaborator")
    @patch.object(GitHubAPIClient, "get_permission")
    @patch.object(GitHubAPIClient, "get_collaborators")
    def test_process_repository_dry_run_no_removal(
        self,
        mock_get_collabs,
        mock_get_perm,
        mock_remove,
        api_client,
        allowed_users,
    ):
        """Test that dry run doesn't call remove."""
        mock_get_collabs.return_value = [{"login": "unauthorized_user"}]
        mock_get_perm.return_value = "read"

        manager = CollaboratorManager(
            api_client=api_client,
            allowed_users=allowed_users,
            dry_run=True,
        )

        repo = {"name": "test-repo", "owner": {"login": "test-org"}}
        result = manager.process_repository(repo)

        mock_remove.assert_not_called()
        assert result.unauthorized_count == 1
        unauthorized = [c for c in result.collaborators if not c.is_authorized]
        assert len(unauthorized) == 1
        assert unauthorized[0].removal_status == "would_remove"

    @patch.object(GitHubAPIClient, "remove_collaborator")
    @patch.object(GitHubAPIClient, "get_permission")
    @patch.object(GitHubAPIClient, "get_collaborators")
    def test_process_repository_apply_mode(
        self,
        mock_get_collabs,
        mock_get_perm,
        mock_remove,
        api_client,
        allowed_users,
    ):
        """Test that apply mode calls remove for unauthorized users."""
        mock_get_collabs.return_value = [{"login": "unauthorized_user"}]
        mock_get_perm.return_value = "read"
        mock_remove.return_value = True

        manager = CollaboratorManager(
            api_client=api_client,
            allowed_users=allowed_users,
            dry_run=False,
        )

        repo = {"name": "test-repo", "owner": {"login": "test-org"}}
        result = manager.process_repository(repo, confirm_removals=False)

        mock_remove.assert_called_once_with(
            "test-org", "test-repo", "unauthorized_user"
        )
        unauthorized = [c for c in result.collaborators if not c.is_authorized]
        assert unauthorized[0].removal_status == "removed"

    @patch.object(GitHubAPIClient, "get_permission")
    @patch.object(GitHubAPIClient, "get_collaborators")
    def test_process_repository_permission_error(
        self,
        mock_get_collabs,
        mock_get_perm,
        api_client,
        allowed_users,
    ):
        """Test handling when permission check fails."""
        mock_get_collabs.return_value = [{"login": "testuser"}]
        mock_get_perm.return_value = None  # Permission check failed

        manager = CollaboratorManager(
            api_client=api_client,
            allowed_users=allowed_users,
            dry_run=True,
        )

        repo = {"name": "test-repo", "owner": {"login": "test-org"}}
        result = manager.process_repository(repo)

        assert result.error_count == 1


class TestUtilityFunctions:
    """Tests for utility functions."""

    def test_load_allowed_users_success(self, tmp_path):
        """Test loading allowed users from file."""
        allowed_file = tmp_path / "allowed.txt"
        allowed_file.write_text(
            "alice\n"
            "bob\n"
            "# This is a comment\n"
            "charlie  extra_stuff\n"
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
        """Test loading from file with only comments."""
        empty_file = tmp_path / "empty.txt"
        empty_file.write_text("# Only comments\n\n  \n")

        with pytest.raises(ValueError, match="No allowed users"):
            load_allowed_users(empty_file)

    def test_load_allowed_users_preserves_case(self, tmp_path):
        """Test that usernames are stored as-is (case preserved)."""
        allowed_file = tmp_path / "allowed.txt"
        allowed_file.write_text("Alice\nBOB\nChArLiE\n")

        users = load_allowed_users(allowed_file)

        assert "Alice" in users
        assert "BOB" in users
        assert "ChArLiE" in users

    def test_parse_arguments_minimal(self):
        """Test parsing minimal required arguments."""
        test_args = [
            "github_cleanup.py",
            "--org",
            "myorg",
            "--allowed-file",
            "allowed.txt",
        ]

        with patch("sys.argv", test_args):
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
            "--org",
            "myorg",
            "--allowed-file",
            "allowed.txt",
            "--token",
            "ghp_token",
            "--repos",
            "repo1,repo2,repo3",
            "--visibility",
            "private",
            "--apply",
            "--yes",
            "--output",
            "report.json",
            "--verbose",
        ]

        with patch("sys.argv", test_args):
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

    def test_collaborator_info(self):
        """Test CollaboratorInfo data class."""
        collab = CollaboratorInfo(
            username="alice",
            permission="admin",
            repo_name="test-repo",
            is_authorized=True,
        )

        assert collab.username == "alice"
        assert collab.permission == "admin"
        assert collab.repo_name == "test-repo"
        assert collab.is_authorized is True
        assert collab.removal_status is None
        assert collab.error is None

    def test_collaborator_info_with_removal(self):
        """Test CollaboratorInfo with removal status."""
        collab = CollaboratorInfo(
            username="baduser",
            permission="read",
            repo_name="test-repo",
            is_authorized=False,
            removal_status="removed",
        )

        assert collab.is_authorized is False
        assert collab.removal_status == "removed"

    def test_repository_result(self):
        """Test RepositoryResult data class."""
        result = RepositoryResult(
            name="test-repo",
            visibility="private",
            unauthorized_count=2,
            authorized_count=3,
            error_count=0,
            collaborators=[],
        )

        assert result.name == "test-repo"
        assert result.visibility == "private"
        assert result.unauthorized_count == 2
        assert result.authorized_count == 3

    def test_summary_report(self):
        """Test SummaryReport data class."""
        report = SummaryReport(
            total_repos_processed=10,
            total_repos_with_errors=2,
            total_collaborators_checked=25,
            total_unauthorized_found=5,
            total_removed=3,
            total_removal_failures=1,
            repositories=[],
        )

        assert report.total_repos_processed == 10
        assert report.total_repos_with_errors == 2
        assert report.total_collaborators_checked == 25
        assert report.total_unauthorized_found == 5
        assert report.total_removed == 3


class TestEdgeCases:
    """Tests for edge cases and error scenarios."""

    @patch.object(GitHubAPIClient, "get_collaborators")
    def test_api_error_returns_empty_collaborators(
        self,
        mock_get_collabs,
        api_client,
        allowed_users,
    ):
        """Test handling when get_collaborators returns empty due to error."""
        mock_get_collabs.return_value = []

        manager = CollaboratorManager(
            api_client=api_client,
            allowed_users=allowed_users,
            dry_run=True,
        )

        repo = {"name": "test-repo", "owner": {"login": "test-org"}}
        result = manager.process_repository(repo)

        assert result.unauthorized_count == 0
        assert result.authorized_count == 0

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_server_error_retry(self, mock_request, mock_sleep, api_client):
        """Test retry on 500 server error."""
        mock_response_500 = Mock()
        mock_response_500.status_code = 500
        mock_response_500.headers = {"X-RateLimit-Remaining": "100"}

        mock_response_200 = Mock()
        mock_response_200.status_code = 200
        mock_response_200.headers = {"X-RateLimit-Remaining": "100"}
        mock_response_200.json.return_value = {}

        mock_request.side_effect = [mock_response_500, mock_response_200]

        response = api_client._make_request(
            "GET", "https://api.github.com/test", "test"
        )
        assert response.status_code == 200

    @patch("github_cleanup.time.sleep")
    @patch("requests.Session.request")
    def test_403_non_rate_limit(self, mock_request, mock_sleep, api_client):
        """Test 403 that is not a rate limit (remaining > 0) returns response."""
        mock_response = Mock()
        mock_response.status_code = 403
        mock_response.headers = {"X-RateLimit-Remaining": "50"}
        mock_request.return_value = mock_response

        response = api_client._make_request(
            "GET", "https://api.github.com/test", "test"
        )
        assert response.status_code == 403


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
