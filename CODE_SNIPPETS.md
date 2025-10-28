# Key Code Snippets from the Fix

## 1. New Method: get_repo_details()
**File:** `/Users/johnw/src/github-cleanup/github_fork_finder.py`
**Lines:** 164-206

```python
@staticmethod
def get_repo_details(owner: str, repo: str, verbose: bool = False) -> Dict[str, Any]:
    """
    Fetch detailed information for a specific repository.

    Args:
        owner: Repository owner (user or organization)
        repo: Repository name
        verbose: Enable verbose output

    Returns:
        Dictionary containing repository details including parent information

    Raises:
        subprocess.CalledProcessError: If gh command fails
        json.JSONDecodeError: If response is not valid JSON
    """
    if verbose:
        print(f"Fetching details for {owner}/{repo}...", file=sys.stderr)

    cmd = [
        'gh', 'api',
        f'/repos/{owner}/{repo}',
        '-X', 'GET',
        '--jq', '.'
    ]

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True,
            timeout=30
        )

        repo_details = json.loads(result.stdout)
        return repo_details

    except subprocess.CalledProcessError as e:
        if verbose:
            print(f"Failed to fetch details for {owner}/{repo}: {e.stderr}", file=sys.stderr)
        raise
```

## 2. Updated analyze() Method - Key Section
**File:** `/Users/johnw/src/github-cleanup/github_fork_finder.py`
**Lines:** 242-263

```python
# Fetch full repository details to get parent information
# The /orgs/{org}/repos endpoint doesn't include parent field
try:
    if self.verbose:
        print(f"Analyzing fork {fork_count}: {repo['name']}...", file=sys.stderr)

    # Get full repo details including parent info
    repo_details = self.cli.get_repo_details(
        owner=self.org_name,
        repo=repo['name'],
        verbose=self.verbose
    )

    # Add a small delay to avoid hitting rate limits
    time.sleep(0.1)

    # Extract parent information
    parent = repo_details.get('parent')
    if not parent:
        if self.verbose:
            print(f"Skipping {repo['name']}: No parent information in detailed response", file=sys.stderr)
        continue

    parent_owner = parent['owner']['login']
```

## 3. Error Handling
**Lines:** 288-296

```python
except subprocess.CalledProcessError as e:
    if self.verbose:
        print(f"Error fetching details for {repo['name']}: {e}", file=sys.stderr)
    # Continue processing other repos
    continue
except (KeyError, json.JSONDecodeError) as e:
    if self.verbose:
        print(f"Error parsing data for {repo['name']}: {e}", file=sys.stderr)
    continue
```

## 4. Summary Logging
**Lines:** 298-299

```python
if self.verbose:
    print(f"Successfully analyzed {len(forks)} forks out of {fork_count} total forks", file=sys.stderr)
```
