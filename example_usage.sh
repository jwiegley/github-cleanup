#!/bin/bash
# Example usage of github_cleanup.py for fork identification

# Example 1: Basic usage - show external forks in table format
echo "Example 1: Basic table output"
echo "Command: ./github_cleanup.py my-org"
echo ""

# Example 2: JSON output to file
echo "Example 2: Export to JSON"
echo "Command: ./github_cleanup.py my-org --format json --output forks.json"
echo ""

# Example 3: CSV export
echo "Example 3: Export to CSV for Excel"
echo "Command: ./github_cleanup.py my-org --format csv --output forks.csv"
echo ""

# Example 4: Verbose mode to see progress
echo "Example 4: Verbose mode for debugging"
echo "Command: ./github_cleanup.py my-org --verbose"
echo ""

# Example 5: Include internal forks
echo "Example 5: Show all forks (including internal)"
echo "Command: ./github_cleanup.py my-org --include-internal"
echo ""

# Example 6: Check help
echo "Example 6: Show help"
echo "Command: ./github_cleanup.py --help"
echo ""

echo "============================================="
echo "Testing Prerequisites"
echo "============================================="

# Check if gh is installed
if command -v gh &> /dev/null; then
    echo "✓ GitHub CLI (gh) is installed"
    gh --version
else
    echo "✗ GitHub CLI (gh) is NOT installed"
    echo "Install from: https://cli.github.com/"
fi

echo ""

# Check if gh is authenticated
if gh auth status &> /dev/null; then
    echo "✓ GitHub CLI is authenticated"
else
    echo "✗ GitHub CLI is NOT authenticated"
    echo "Run: gh auth login"
fi

echo ""

# Check Python version
if command -v python3 &> /dev/null; then
    echo "✓ Python 3 is installed"
    python3 --version
else
    echo "✗ Python 3 is NOT installed"
fi

echo ""
echo "============================================="
echo "Ready to run the script!"
echo "============================================="
echo ""
echo "Try: ./github_cleanup.py YOUR_ORG_NAME"
