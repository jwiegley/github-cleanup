# Contributing to GitHub Cleanup

Thank you for considering contributing to this project! This document provides guidelines and instructions for contributing.

## Development Setup

1. Fork and clone the repository:
```bash
git clone https://github.com/yourusername/github-cleanup.git
cd github-cleanup
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install development dependencies:
```bash
pip install -r requirements.txt
pip install flake8 mypy pylint black
```

## Development Workflow

### Running Tests

Run the full test suite:
```bash
make test
```

Run with coverage:
```bash
make coverage
```

Run specific test class:
```bash
pytest test_github_cleanup.py::TestGitHubClient -v
```

### Code Quality

Before submitting a PR, ensure code quality:

```bash
# Run all linters
make lint

# Format code with black
black github_cleanup.py test_github_cleanup.py

# Check types
mypy github_cleanup.py --ignore-missing-imports
```

### Testing Your Changes

1. Create a test organization or use a sandbox environment
2. Run in dry-run mode first:
```bash
python github_cleanup.py --org test-org --allowed-file test_allowed.txt --verbose
```

3. Verify output and logs are correct

## Coding Standards

### Python Style

- Follow PEP 8 guidelines
- Maximum line length: 100 characters
- Use type hints for all function signatures
- Write comprehensive docstrings

Example:
```python
def process_repository(self, repo: Dict) -> ProcessingResult:
    """
    Process a single repository to clean up collaborators.

    Args:
        repo: Repository dictionary from GitHub API

    Returns:
        ProcessingResult with details of the operation
    """
    # Implementation
```

### Documentation

- All public functions must have docstrings
- Include examples for complex functionality
- Update README.md for new features
- Add inline comments for non-obvious logic

### Testing

- Maintain >90% test coverage
- Write unit tests for all new functions
- Include edge cases and error scenarios
- Use meaningful test names

Example test naming:
```python
def test_remove_collaborator_dry_run(self):
    """Test removing collaborator in dry-run mode."""
```

## Pull Request Process

1. **Create a feature branch**:
```bash
git checkout -b feature/your-feature-name
```

2. **Make your changes**:
- Write code following the style guide
- Add/update tests
- Update documentation

3. **Test thoroughly**:
```bash
make test
make lint
```

4. **Commit with clear messages**:
```bash
git commit -m "feat: add support for enterprise accounts"
```

Use conventional commit messages:
- `feat:` - New feature
- `fix:` - Bug fix
- `docs:` - Documentation changes
- `test:` - Test changes
- `refactor:` - Code refactoring
- `chore:` - Maintenance tasks

5. **Push and create PR**:
```bash
git push origin feature/your-feature-name
```

6. **PR Description**:
- Describe the changes clearly
- Reference related issues
- Include testing instructions
- Add screenshots if applicable

## Bug Reports

When reporting bugs, include:

1. **Description**: Clear description of the issue
2. **Steps to Reproduce**: Exact steps to reproduce the behavior
3. **Expected Behavior**: What you expected to happen
4. **Actual Behavior**: What actually happened
5. **Environment**:
   - Python version
   - OS and version
   - Script version

Example:
```markdown
## Bug Description
Rate limiting not properly handled for organization with >100 repos

## Steps to Reproduce
1. Run script against large organization
2. Observe rate limit errors

## Expected Behavior
Script should wait when rate limited

## Actual Behavior
Script fails with rate limit error

## Environment
- Python 3.11.5
- macOS 14.1
- Script version 1.0.0
```

## Feature Requests

When requesting features, include:

1. **Use Case**: Why is this feature needed?
2. **Proposed Solution**: How should it work?
3. **Alternatives**: Other approaches considered
4. **Additional Context**: Any other relevant information

## Code Review Guidelines

As a reviewer, check for:

- [ ] Code follows style guidelines
- [ ] Tests are comprehensive
- [ ] Documentation is updated
- [ ] No breaking changes (or properly documented)
- [ ] Error handling is robust
- [ ] Performance implications considered
- [ ] Security implications considered

## Release Process

1. Update version in `setup.py`
2. Update CHANGELOG.md
3. Create release tag:
```bash
git tag -a v1.1.0 -m "Release version 1.1.0"
git push origin v1.1.0
```

## Questions?

- Open an issue for questions
- Check existing issues and PRs
- Review the README.md for usage examples

## License

By contributing, you agree that your contributions will be licensed under the same license as the project.
