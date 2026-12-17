#!/usr/bin/env python3
"""Exercise the UI in a real browser against an isolated preview server."""

from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "test-results" / "browser"


def check_flow(browser, base, password):
    context = browser.new_context(viewport={"width": 1440, "height": 1100})
    context.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
    page = context.new_page()
    page.set_default_timeout(20000)
    expect.set_options(timeout=20000)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    try:
        page.goto(base)
        expect(page.locator("#login-view")).to_be_visible()
        page.locator("#password").fill("wrong-password")
        page.locator("#login-form button").click()
        expect(page.locator("#feedback")).to_contain_text("Incorrect password")
        page.locator("#password").fill(password)
        page.locator("#login-form button").click()
        expect(page.locator("#studio")).to_be_visible()
        expect(page.locator("#demo-notice")).to_be_visible()
        expect(page.locator(".card")).to_have_count(3)
        expect(page.locator("#stop")).to_be_disabled()

        page.locator("#model-vllm").select_option("custom")
        custom = page.locator("[data-project=vllm] .custom-model")
        expect(custom).to_be_visible()
        page.locator("[data-project=vllm] .start").click()
        assert custom.evaluate("element => !element.validity.valid")
        page.locator("#model-vllm").select_option("qwen-small")
        page.locator("[data-project=vllm] .start").click()
        expect(page.locator("[data-project=omni] .start")).to_be_disabled()
        expect(page.locator("#phase")).to_have_text("Ready")
        expect(page.locator(".card.active")).to_have_count(1)

        page.locator("#show-connections").click()
        expect(page.locator("#api-url")).to_have_value(base + "/v1")
        expect(page.get_by_label("Model ID", exact=True)).to_have_value("Qwen/Qwen2.5-1.5B-Instruct")
        page.locator("#copy-model-id").click()
        expect(page.locator("#model-id-copy-status")).to_have_text("Model ID copied.")
        assert page.evaluate("navigator.clipboard.readText()") == "Qwen/Qwen2.5-1.5B-Instruct"
        expect(page.locator("#example")).to_contain_text("chat/completions")
        vllm_key = page.locator("#api-key").input_value()
        page.locator("#connection-project").select_option("omni")
        expect(page.locator("#example")).to_contain_text("images/generations")
        expect(page.locator("#model-id")).to_have_value("")
        expect(page.locator("#copy-model-id")).to_be_disabled()
        assert page.locator("#api-key").input_value() != vllm_key
        page.locator("#connection-project").select_option("comfyui")
        expect(page.locator("#example")).to_contain_text("/comfy/system_stats")
        expect(page.locator("#model-id-field")).to_be_hidden()
        page.locator("#show-connections").click()

        page.locator("[data-project=omni] .start").click()
        expect(page.locator("[data-project=omni].active")).to_be_visible()
        expect(page.locator("[data-project=vllm] .container-state")).to_have_text("Stopped")
        expect(page.locator(".card.active")).to_have_count(1)

        page.locator(".logs summary").click()
        page.locator("#log-project").select_option("omni")
        page.locator("#refresh-logs").click()
        expect(page.locator("#log-output")).to_contain_text("PREVIEW")
        page.locator(".logs summary").click()

        english_phase = page.locator("#phase").text_content()
        english_message = page.locator("#status-message").text_content()
        page.locator("#language").select_option("sv")
        expect(page.locator("html")).to_have_attribute("lang", "sv")
        expect(page.locator("[data-project=omni].active")).to_be_visible()
        expect(page.locator("#studio")).to_be_visible()
        expect(page.locator("#phase")).not_to_have_text(english_phase)
        expect(page.locator("#status-message")).not_to_have_text(english_message)
        swedish_phase = page.locator("#phase").text_content()
        page.locator("#language").select_option("de")
        expect(page.locator("html")).to_have_attribute("lang", "de")
        expect(page.locator("[data-project=omni].active")).to_be_visible()
        expect(page.locator("#phase")).not_to_have_text(english_phase)
        expect(page.locator("#phase")).not_to_have_text(swedish_phase)
        page.locator("#language").select_option("fi")
        expect(page.locator("html")).to_have_attribute("lang", "fi")
        expect(page.locator("[data-project=omni].active")).to_be_visible()
        expect(page.locator("#phase")).to_have_text("Käyttövalmis")
        expect(page.locator("#status-message")).to_contain_text("käyttövalmis")
        page.locator("#language").select_option("en")
        expect(page.locator("#phase")).to_have_text(english_phase)

        page.locator("#model-vllm").select_option("custom")
        custom.fill("demo/fail")
        page.locator("[data-project=vllm] .start").click()
        expect(page.locator("#status-error")).to_contain_text("test error")
        expect(page.locator("[data-project=comfyui] .start")).to_be_enabled()

        page.locator("[data-project=comfyui] .start").click()
        expect(page.locator("[data-project=comfyui].active")).to_be_visible()
        expect(page.locator("#open-comfy")).to_be_hidden()
        expect(page.locator("#comfy-demo-note")).to_be_visible()
        page.screenshot(path=str(RESULTS / "desktop.png"), full_page=True)

        for width in (375, 390, 768):
            page.set_viewport_size({"width": width, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"Horizontal overflow at {width}px"
            for selector in ("[data-project=vllm] .start", "[data-project=omni] .start", "[data-project=comfyui] .start"):
                assert page.locator(selector).bounding_box()["width"] >= 40
            page.screenshot(path=str(RESULTS / f"width-{width}.png"), full_page=True)

        page.locator("#stop").click()
        expect(page.locator("#phase")).to_have_text("Idle")
        page.locator("#logout").click()
        expect(page.locator("#login-view")).to_be_visible()
        expect(page.locator("#api-key")).to_have_value("")
        expect(page.locator("#api-url")).to_have_value("")
        page.reload()
        expect(page.locator("#login-view")).to_be_visible()
        assert not errors, errors
    except Exception:
        page.screenshot(path=str(RESULTS / "failure.png"), full_page=True)
        raise
    finally:
        context.close()


def check_storage_view(browser, base, password):
    """Use a simulated inventory while keeping the real login and frontend."""
    context = browser.new_context(viewport={"width": 375, "height": 844})
    page = context.new_page()
    gib = 1024**3
    storage = {
        "available": True, "automatic": False, "removed": [], "unknown_comfy_bytes": 0,
        "volumes": [{"labels": ["Hugging Face", "ComfyUI"], "total": 200 * gib, "free": 6 * gib,
                     "models": 42 * gib, "reserve": 10 * gib}],
        "models": [{"repo": "Qwen/Qwen2.5-Coder-32B-Instruct", "status": "partial", "last_used": None,
                    "hf_bytes": 42 * gib, "comfy_bytes": 0, "reclaimable": 42 * gib,
                    "pinned": False, "deletable": True}],
    }

    def show_catalog(route):
        response = route.fetch()
        data = response.json()
        data["demo"] = False
        route.fulfill(response=response, json=data)

    def change_policy(route):
        assert route.request.headers.get("x-csrf-token")
        storage["automatic"] = route.request.post_data_json["enabled"]
        route.fulfill(json=storage)

    try:
        page.route("**/api/catalog", show_catalog)
        page.route("**/api/storage", lambda route: route.fulfill(json=storage))
        page.route("**/api/storage/policy", change_policy)
        page.goto(base)
        page.locator("#password").fill(password)
        page.locator("#login-form button").click()
        expect(page.locator("#storage-summary")).to_contain_text("6 GiB free")
        page.locator("#storage-details summary").click()
        expect(page.locator("#stored-models")).to_contain_text("Partial")
        expect(page.locator("#automatic-eviction")).not_to_be_checked()
        page.locator("#automatic-eviction").check()
        expect(page.locator("#automatic-eviction")).to_be_enabled()
        expect(page.locator("#automatic-eviction")).to_be_checked()
        assert storage["automatic"] is True
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    finally:
        context.close()


@contextmanager
def preview_server(port, password, log_name):
    base = f"http://127.0.0.1:{port}"
    env = dict(os.environ, DEMO_PASSWORD=password)
    with (RESULTS / log_name).open("w") as log:
        server = subprocess.Popen([sys.executable, str(ROOT / "scripts/dev.py"), "--port", str(port)],
                                  cwd=ROOT, env=env, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 30
            while True:
                if server.poll() is not None:
                    raise RuntimeError(f"The preview server stopped. See {RESULTS / log_name}.")
                try:
                    with urlopen(base + "/healthz", timeout=1) as response:
                        if response.status == 200:
                            break
                except (URLError, TimeoutError):
                    pass
                if time.monotonic() >= deadline:
                    raise TimeoutError("The preview server did not start within 30 seconds.")
                time.sleep(.1)
            yield base
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    password = secrets.token_urlsafe(24)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 375, "height": 844})
            with preview_server(port, password, "server.log") as base:
                check_flow(browser, base, password)
                check_storage_view(browser, base, password)
                page.goto(base)
                page.locator("#language").select_option("de")
                expect(page.locator("html")).to_have_attribute("lang", "de")
                page.locator("#password").fill("wrong-password")
                page.locator("#login-form button").click()
                expect(page.locator("#feedback")).to_contain_text("Passwort")
                expect(page.locator("#feedback")).not_to_contain_text("Incorrect password")
                page.locator("#language").select_option("fi")
                expect(page.locator("html")).to_have_attribute("lang", "fi")
                expect(page.locator("#feedback")).to_contain_text("salasana")
                finnish_label = page.locator("#login-form label").text_content()
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            with preview_server(port, password, "server-restarted.log") as base:
                page.reload()
                expect(page.locator("#login-view")).to_be_visible()
                expect(page.locator("html")).to_have_attribute("lang", "fi")
                expect(page.locator("#language")).to_have_value("fi")
                expect(page.locator("#login-form label")).to_have_text(finnish_label)
        finally:
            browser.close()
    print("Browser checks passed for authentication, switching models, errors, API instructions, logs, storage, language persistence, and mobile layouts.")
    print(f"Screenshots: {RESULTS}")


if __name__ == "__main__":
    main()
