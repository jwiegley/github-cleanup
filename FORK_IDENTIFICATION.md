# GitHub Fork Identification Tool

A production-ready Python script to identify forked repositories in a GitHub organization and determine which ones are external forks (forked from other organizations).

## Features

- Identifies all forked repositories in a GitHub organization
- Distinguishes between external forks (from other orgs) and internal forks (within the same org)
- Uses GitHub CLI (`gh`) for authentication and API access
- Supports multiple output formats: table, JSON, and CSV
- Handles pagination automatically for organizations with many repositories
- Provides comprehensive error handling and clear error messages
- Includes verbose mode for debugging
- Type-annotated with comprehensive docstrings

## Prerequisites

- Python 3.7 or higher (uses only standard library)
- GitHub CLI (`gh`) installed and authenticated

### Installing GitHub CLI

Visit [https://cli.github.com/](https://cli.github.com/) for installation instructions.

After installation, authenticate with:

```bash
gh auth login
```

## Installation

No additional Python dependencies are required - the script uses only Python standard library modules.

Simply make the script executable:

```bash
chmod +x github_cleanup.py
```

## Usage

### Basic Usage

Identify external forks in an organization:

```bash
./github_cleanup.py my-org
```

Or using Python directly:

```bash
python3 github_cleanup.py my-org
```

### Output Formats

**Table format (default):**
```bash
./github_cleanup.py my-org
```

**JSON format:**
```bash
./github_cleanup.py my-org --format json
```

**CSV format:**
```bash
./github_cleanup.py my-org --format csv
```

### Saving Output to a File

```bash
./github_cleanup.py my-org --format json --output forks.json
./github_cleanup.py my-org --format csv --output forks.csv
```

### Including Internal Forks

By default, only external forks are shown. To include internal forks:

```bash
./github_cleanup.py my-org --include-internal
```

### Verbose Mode

For debugging or to see progress information:

```bash
./github_cleanup.py my-org --verbose
```

## Command-Line Options

```
positional arguments:
  organization          GitHub organization name to analyze

options:
  -h, --help            Show help message and exit
  -f, --format          Output format: table, json, or csv (default: table)
  -o, --output          Output file path (default: stdout)
  --external-only       Show only external forks (default: True)
  --include-internal    Include internal forks within the same organization
  -v, --verbose         Enable verbose output for debugging
```

## Output Information

The tool provides the following information for each fork:

- **Repository name**: The name of the forked repository in your organization
- **Full name**: The complete path (org/repo)
- **Parent repository**: The original repository that was forked
- **Parent owner**: The organization or user that owns the parent
- **Stars**: Number of stars the fork has
- **Forks**: Number of times the fork has been forked
- **Visibility**: Whether the repository is public, private, or internal
- **Last updated**: When the repository was last updated
- **URLs**: Direct links to both the fork and parent repository

## Example Output

### Table Format

```
==========================================================================================
Repository                 Parent Repository              Stars    Visibility   Last Updated
==========================================================================================
awesome-project            upstream/awesome-project       5        public       2025-10-15 14:30:00 UTC
my-fork                    someorg/original-repo          0        private      2025-10-20 09:15:00 UTC
==========================================================================================
Total external forks: 2
```

### JSON Format

```json
{
  "total_external_forks": 2,
  "forks": [
    {
      "name": "awesome-project",
      "full_name": "my-org/awesome-project",
      "parent": {
        "full_name": "upstream/awesome-project",
        "owner": "upstream",
        "repo": "awesome-project",
        "url": "https://github.com/upstream/awesome-project"
      },
      "description": "An awesome project",
      "stats": {
        "stars": 5,
        "forks": 2
      },
      "last_updated": "2025-10-15 14:30:00 UTC",
      "visibility": "public",
      "url": "https://github.com/my-org/awesome-project",
      "is_external_fork": true
    }
  ]
}
```

## Error Handling

The script handles various error conditions gracefully:

- **GitHub CLI not installed**: Provides installation instructions
- **Not authenticated**: Prompts to run `gh auth login`
- **Organization not found**: Clear error message with organization name
- **API rate limiting**: Automatically handled through pagination
- **Network errors**: Graceful error messages with details
- **Invalid JSON**: Reports parsing errors with context

## Exit Codes

- `0`: Success
- `1`: Error (missing dependencies, API errors, etc.)
- `130`: Cancelled by user (Ctrl+C)

## Implementation Details

### Architecture

The script is organized into several classes following SOLID principles:

- **GitHubCLI**: Handles all GitHub CLI interactions
- **ForkAnalyzer**: Analyzes repositories to identify forks
- **ForkInfo**: Data class representing fork information
- **OutputFormatter**: Formats output in different styles

### Type Safety

All functions include comprehensive type hints for better IDE support and static analysis:

```python
def analyze(self) -> List[ForkInfo]:
    """Analyze all repositories and identify external forks."""
```

### Error Handling

The script includes multiple layers of error handling:

1. Prerequisite checks (gh installation, authentication)
2. API error handling with specific error messages
3. JSON parsing validation
4. Timeout protection for subprocess calls
5. Graceful keyboard interrupt handling

## Use Cases

This tool is useful for:

1. **Audit and cleanup**: Identifying unused or outdated forks
2. **Dependency tracking**: Understanding which external projects your org depends on
3. **Security review**: Identifying external code sources in your organization
4. **Repository organization**: Planning repository cleanup or archival
5. **Contribution tracking**: Finding repositories where your team contributes upstream

## Limitations

- Requires `gh` CLI to be installed and authenticated
- Only shows repositories accessible to the authenticated user
- Pagination may be slow for organizations with thousands of repositories
- GitHub API rate limits apply (though `gh` handles authentication tokens)

## Contributing

Suggestions and improvements welcome! This script follows:

- PEP 8 style guidelines
- Python type hints (PEP 484)
- Comprehensive docstrings (Google style)
- Clean code principles

## License

MIT License - Feel free to use and modify as needed.

## Author

Generated by Claude (Anthropic)
