# Repository Guidelines

## Project Structure

`app/` contains the Python application. `app/cli.py` exposes the `bio-jobs` commands, and `app/sources/` contains job source adapters, including ATS integrations in `app/sources/ats/`. Numbered SQL migrations live in `migrations/`. Source definitions live in `config/sources.yaml` and `firms.yaml`. Use `docs/` for setup, command, and workflow details. Tests live in `tests/unit/` and `tests/integration/`, with sanitized HTML and JSON fixtures in `tests/fixtures/`.

## Build, Test, and Development Commands

- `./setup.sh` sets up the local environment. For dependency and browser installation, run `uv sync` and `uv run playwright install chromium`.
- `uv run bio-jobs help` lists CLI commands. After configuring the app, run `uv run bio-jobs doctor` to check the setup.
- `uv build` builds the source distribution and wheel. Hatch derives the version from Git tags.
- `uv run ruff check app tests` lints Python code. `uv run ruff format --check app tests` checks formatting.
- `uv run pytest` runs the default offline suite. GitHub Actions runs the same lint, format, and test checks with Chromium installed.

## Coding Style and Naming

Use Python 3.12-compatible syntax, four-space indentation, and Ruff's 100-character line length. Use `snake_case` for modules and functions and `PascalCase` for classes. Follow the numbered migration pattern, such as `011_attended_override.sql`, when changing the SQLite schema.

## Testing

Name pytest modules and functions with the `test_` prefix. Put isolated behavior in `tests/unit/` and CLI, database, adapter, or browser workflows in `tests/integration/`. Use sanitized fixtures for external responses. Run a focused check with `uv run pytest tests/integration/test_cli.py`. For opt-in network checks, use `uv run pytest --live -m live -s`.

## Commits and Pull Requests

Use Conventional Commits for every branch commit and PR title, such as `fix(review): confirm low-scoring applications`. Summarize the behavior change and checks run in the PR description, and link related issues when available. Submit changes to `main` through a PR, wait for the `test` check to pass, and use a merge commit. Merge `main` into your branch when updating it.

## Local Configuration

Keep API keys, real résumés, application answers, and local databases out of Git. Use the tracked example files to document configuration changes.
