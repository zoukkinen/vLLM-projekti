# Test the dashboard locally

## Start the preview

The preview uses real login and dashboard HTTP APIs. It simulates all three model services in memory, so no Docker, NVIDIA driver, Hugging Face credentials, or model weights are required. The preview leaves any existing `.env` untouched and does not read it.

Run these commands from the repository root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/dev.py
```

If you already installed the virtual environment, run only the last command. Open **http://127.0.0.1:8080** and use the preview password printed in the terminal. Stop with `Ctrl+C`. To change the port, run `scripts/dev.py --port 8081`.

The service listens only on `127.0.0.1`. Every startup generates a new password and test API keys unless you set `DEMO_PASSWORD` to a custom preview password of at least 16 characters. The preview keeps server state in a temporary directory. The production dashboard uses `ADMIN_PASSWORD`.

## What to check in the preview

1. Try an incorrect password, then a valid one. Check logout and reload. Switch among English, Swedish, German, and Finnish and check that the choice persists after reload, logout, and a server restart on the same origin. English is the default when no preference has been saved.
2. Check the model choices for all three environments and the custom Hugging Face ID field. An empty custom model should prevent startup.
3. Start a model and verify download, startup, and readiness states. Other start and stop buttons are disabled in the meantime.
4. Switch environments. Only one card should show a running environment.
5. Reveal the API URL, separate key, and example request for each environment. In preview mode the model API returns HTTP 501.
6. Open and refresh the service log. Logout must clear the connection details and log.
7. Select `demo/fail` as a custom vLLM model. Verify the simulated download error in the dashboard and then start another model.
8. Check the desktop layout and widths of 375, 390, and 768 pixels. Review text, buttons, focus, scrolling, and horizontal overflow.

The dashboard indicates that the ComfyUI editor is unavailable in preview mode. Test the actual `/comfy/` proxy separately on the GPU server.

## Automated tests

Install Node.js 22.8 or newer for DOM tests. Run Python, HTTP, and DOM tests with:

```bash
.venv/bin/python -m pytest -q
npm ci
npm run test:ui
```

The DOM tests use jsdom to run `app.js` with `i18n.js` and mocked network responses. They verify event handlers, state, model selection, errors, connection details, logout, and translation coverage. Use the Chromium test to check CSS layout and actual browser behavior.

Use English `snake_case` keys in `i18n.js`, such as `show_connections`. Keep translation values in English, Swedish, German, and Finnish order. For model-specific keys, replace hyphens in the catalog ID with underscores, as in `note_qwen_small`.

The Chromium test starts its own preview server on a random local port, uses real dashboard HTTP responses, and restarts the server on the same origin to verify that the language preference survives:

```bash
.venv/bin/pip install -r requirements-browser.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python scripts/check_browser.py
```

Screenshots and server logs go to `test-results/browser/`, which is excluded from Git. On Linux, Chromium may require system libraries. The Ubuntu workflow installs them with Playwright's `--with-deps` flag. On Bluefin, follow that distribution's packaging and development environment practices. GitHub Actions has a separate browser test job.

## Verification on November 9, 2026

- 36 Python and HTTP tests and 9 DOM tests passed.
- Fixed start buttons staying disabled after a network error, button locking while a request is pending, validation of empty custom model input, and clearing information on logout.
- Added a regression test to prevent a delayed connection response from restoring API keys after logout.
- The sandbox blocked Chromium with `Operation not permitted` and prevented local TCP socket creation with `PermissionError: [Errno 1]`. The preview could not remain running in that session.
- The real browser run, screenshots, mobile layout, and GitHub Actions run were pending at the time. The browser test can be repeated locally or in CI.

As in the previous verification, the Python run used an external test driver to limit selector waits in the sandbox. The application and test expectations stayed the same.

## Login rate limit fix on November 9, 2026

A successful login resets failed attempts. Concurrent attempts are counted under a lock, and the browser sends only one login request at a time. Eight failed attempts from the same address still trigger the limit. The response includes the remaining wait and a `Retry-After` header. Requests during the lockout do not extend it.

A separate check against the local dashboard at `http://127.0.0.1:8080` returned HTTP 200 and a valid login response with the configured password. The password and session credentials were omitted from the documentation. Restart the service process after updating the source. Docker deployments also require rebuilding the dashboard image.
