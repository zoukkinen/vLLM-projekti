# Repository Guidelines

## Project Status & Structure

This repository is currently an initial workspace: no application source, tests, dependency manifests, or build configuration are present. The directory name suggests a vLLM project, but its architecture and runtime requirements have not been established.

When adding the first implementation, document its purpose and setup in `README.md`. Prefer `src/` for application code, `tests/` for automated tests, `docs/` for architecture and operating instructions, and `scripts/` for repeatable development tasks. Create directories only when needed.

## Build, Test, and Development Commands

No build, test, lint, or local server commands are configured yet. Do not assume that `pytest`, `npm test`, or a vLLM launch command works in this workspace.

Introduce a dependency manifest and document exact installation, execution, and verification commands alongside the first runnable code. Include required runtime versions and, if applicable, GPU, driver, model, and memory requirements. Keep machine-specific settings configurable.

## Coding Style & Naming Conventions

Follow the conventions of the language and tooling selected for the implementation. For Python additions, use four-space indentation, `snake_case` for functions and modules, and `PascalCase` for classes. Prefer descriptive names and small modules with explicit responsibilities.

No formatter or linter is configured. When introducing one, commit its configuration and document the command contributors should run.

## Testing Guidelines

No testing framework or coverage threshold currently exists. Add automated tests with new behavior and regression tests for bug fixes. For Python tests, prefer `tests/test_<module>.py` naming.

Separate lightweight tests from checks requiring GPUs, downloaded model weights, or external services. Document prerequisites and report exactly which checks ran.

## Commit & Pull Request Guidelines

Git history is unavailable here, so no existing commit convention can be verified. Use concise, imperative commit subjects, such as `Add inference configuration loader`.

Pull requests should explain the problem, changes, verification results, and configuration impact. Link relevant issues and identify any untested hardware-dependent behavior.

## Security & Configuration

Never commit credentials, access tokens, downloaded model weights, or private datasets. Provide sanitized configuration examples and ignore local secrets, caches, and generated outputs.
