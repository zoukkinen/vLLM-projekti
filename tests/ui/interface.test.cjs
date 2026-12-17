const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const { JSDOM, VirtualConsole } = require("jsdom");

const html = fs.readFileSync("src/launcher/static/index.html", "utf8");
const translations = fs.readFileSync("src/launcher/static/i18n.js", "utf8");
const script = fs.readFileSync("src/launcher/static/app.js", "utf8");
const catalog = JSON.parse(fs.readFileSync("config/models.json", "utf8"));

async function until(condition) {
  for (let i = 0; i < 150; i++) {
    if (condition()) return;
    await new Promise((resolve) => setTimeout(resolve, 5));
  }
  assert.ok(condition(), "UI did not reach the expected state");
}

async function harness({ demo = false, savedLanguage, updater = false, job = null } = {}) {
  const errors = [];
  const virtualConsole = new VirtualConsole();
  virtualConsole.on("jsdomError", (error) => errors.push(error));
  const dom = new JSDOM(html, { url: "http://localhost:8080", runScripts: "outside-only", virtualConsole });
  const { window } = dom;
  const $ = (selector) => window.document.querySelector(selector);
  const calls = [];
  let authenticated = false;
  let poll;
  let failStart = false;
  let holdStart;
  let holdConnections;
  let holdLogin;
  const update = {
    available: updater,
    configured: updater,
    installed: { version: "v0.1.0-alpha.7", commit: "a".repeat(40) },
    job,
  };
  let release = {
    version: "v0.1.0-alpha.8",
    url: "https://github.com/zoukkinen/vLLM-projekti/releases/tag/v0.1.0-alpha.8",
    notes: "<script>Not HTML</script>",
  };
  let failUpdateStatus = false;
  let failUpdateCheck = false;
  const storage = {
    available: true, automatic: false, removed: [], unknown_comfy_bytes: 0,
    volumes: [{ labels: ["Hugging Face", "ComfyUI"], free: 8 * 1024 ** 3, total: 32 * 1024 ** 3, models: 4 * 1024 ** 3 }],
    models: [{ repo: "Qwen/old-model", status: "partial", last_used: null, hf_bytes: 4 * 1024 ** 3,
      comfy_bytes: 0, reclaimable: 4 * 1024 ** 3, pinned: false, deletable: true }],
  };
  let state = {
    phase: "idle", project: null, model: null, message: "Choose an environment.",
    error: null, busy: false, containers: { vllm: "created", omni: "created", comfyui: "created" },
  };
  window.setInterval = (callback) => { poll = callback; return 1; };
  window.fetch = async (path, options = {}) => {
    calls.push({ path, options });
    const result = (data, status = 200) => ({ ok: status < 400, status, json: async () => structuredClone(data) });
    if (path === "/api/login") {
      if (holdLogin) await holdLogin;
      if (JSON.parse(options.body).password !== "local-test-password") {
        return result({ detail: "Incorrect password.", error_key: "invalid_password", error_params: {} }, 401);
      }
      authenticated = true;
      return result({ csrf: "test-csrf" });
    }
    if (!authenticated) return result({ detail: "Sign in." }, 401);
    if (path === "/api/session") return result({ csrf: "test-csrf" });
    if (path === "/api/catalog") return result({ models: catalog, hf_token_set: false, demo });
    if (path === "/api/status") return result(state);
    if (path === "/api/updates/status") {
      if (failUpdateStatus) throw new Error("Dashboard is restarting");
      return result(update);
    }
    if (path === "/api/updates/check") {
      if (failUpdateCheck) return result({ error_key: "request_failed", detail: "Check failed." }, 502);
      return result({ ...update, release });
    }
    if (path === "/api/updates") {
      update.job = { id: "job1", version: JSON.parse(options.body).version, phase: "queued", busy: true };
      return result(update, 202);
    }
    if (path === "/api/storage") return result(storage);
    if (path === "/api/storage/estimate") return result({
      download_bytes: 9 * 1024 ** 3, copy_bytes: 0, shortage_bytes: 11 * 1024 ** 3, candidates: [],
    });
    if (path === "/api/storage/policy") {
      storage.automatic = JSON.parse(options.body).enabled;
      return result(storage);
    }
    if (path === "/api/storage/delete") {
      storage.models = storage.models.filter((model) => model.repo !== JSON.parse(options.body).repo);
      return result(storage);
    }
    if (path === "/api/start") {
      if (holdStart) await holdStart;
      if (failStart) throw new Error("Test network error");
      const body = JSON.parse(options.body);
      const model = body.custom_repo
        ? { name: body.custom_repo, repo: body.custom_repo }
        : catalog[body.project].find((model) => model.id === body.model_id);
      state = { ...state, phase: "downloading", project: body.project, model, busy: true, message: "Downloading…" };
      return result({ accepted: true }, 202);
    }
    if (path === "/api/stop") {
      state = { ...state, phase: "idle", project: null, model: null, busy: false };
      return result({ accepted: true }, 202);
    }
    if (path === "/api/connections") {
      if (holdConnections) await holdConnections;
      return result(Object.fromEntries(
        Object.keys(catalog).map((p) => [p, { key: `test-key-${p}`, path: p === "comfyui" ? "/comfy/" : "/v1" }]),
      ));
    }
    if (path.startsWith("/api/logs/")) return result({ logs: "<script>untrusted log</script>" });
    if (path === "/api/logout") { authenticated = false; return result({ ok: true }); }
    throw new Error(`Unexpected request: ${path}`);
  };
  if (savedLanguage !== undefined) window.localStorage.setItem("gpu-studio-language", savedLanguage);
  window.eval(translations + "\n" + script);
  await until(() => calls.some((call) => call.path === "/api/session"));
  await new Promise((resolve) => setTimeout(resolve, 10));
  return {
    $, window, dom, calls, errors, update,
    get state() { return state; },
    set state(value) { state = value; },
    set failStart(value) { failStart = value; },
    set holdStart(value) { holdStart = value; },
    set holdConnections(value) { holdConnections = value; },
    set holdLogin(value) { holdLogin = value; },
    set release(value) { release = value; },
    set failUpdateStatus(value) { failUpdateStatus = value; },
    set failUpdateCheck(value) { failUpdateCheck = value; },
    async tick() { await poll(); },
    change(selector, value) {
      $(selector).value = value;
      $(selector).dispatchEvent(new window.Event("change", { bubbles: true }));
    },
    async login() {
      $("#password").value = "local-test-password";
      $("#login-form").dispatchEvent(new window.Event("submit", { bubbles: true, cancelable: true }));
      await until(() => !$("#studio").hidden && $("#phase").textContent === "Idle");
    },
  };
}

test("translations use the same placeholders for every supported language and cover the page", () => {
  const dom = new JSDOM(html, { runScripts: "outside-only" });
  try {
    const { messages, languageColumns } = dom.window.eval(translations + "\n({ messages, languageColumns });");
    const options = dom.window.document.querySelectorAll("#language option");
    assert.deepEqual([...options].map(({ value }) => value), Object.keys(languageColumns));
    const placeholders = (value) => [...value.matchAll(/\{(\w+)\}/g)].map((match) => match[1]).sort();
    for (const [key, values] of Object.entries(messages)) {
      assert.match(key, /^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$/);
      assert.equal(values.length, Object.keys(languageColumns).length, key);
      assert.ok(values.every((value) => typeof value === "string" && value.trim()), key);
      for (const value of values.slice(1)) {
        assert.deepEqual(placeholders(value), placeholders(values[0]), key);
      }
    }
    for (const attribute of ["data-i18n", "data-i18n-aria-label", "data-i18n-placeholder"]) {
      for (const element of dom.window.document.querySelectorAll(`[${attribute}]`)) {
        const key = element.getAttribute(attribute);
        assert.ok(Object.hasOwn(messages, key), key);
      }
    }
  } finally {
    dom.window.close();
  }
});

test("model translations resolve from catalog IDs with hyphens", async (t) => {
  const h = await harness();
  t.after(() => h.dom.window.close());
  await h.login();
  const select = h.$("#model-vllm");
  const note = h.$("[data-project=vllm] .model-note");
  h.change("#model-vllm", "qwen-small");
  const english = [select.selectedOptions[0].textContent, note.textContent];
  h.change("#language", "sv");
  assert.equal(select.value, "qwen-small");
  assert.match(select.selectedOptions[0].textContent, /första test/);
  assert.notEqual(note.textContent, english[1]);
  h.change("#language", "fi");
  assert.equal(select.value, "qwen-small");
  assert.match(note.textContent, /malli/i);
  h.change("#language", "en");
  assert.deepEqual([select.selectedOptions[0].textContent, note.textContent], english);
});

test("wrong password stays on login; successful login shows three environments", async (t) => {
  const h = await harness(); t.after(() => h.dom.window.close());
  h.$("#password").value = "wrong";
  h.$("#login-form").dispatchEvent(new h.window.Event("submit", { cancelable: true }));
  await until(() => !h.$("#feedback").hidden);
  assert.match(h.$("#feedback").textContent, /Incorrect password/);
  assert.equal(h.$("#studio").hidden, true);
  await h.login();
  assert.equal(h.window.document.querySelectorAll(".card").length, 3);
  assert.equal(h.$("#password").value, "");
  assert.equal(h.$("#stop").disabled, true);
  assert.equal(h.$("#feedback").hidden, true);
  assert.equal(h.errors.length, 0);
});

test("update checking is authenticated and safely renders release notes and links", async (t) => {
  const h = await harness({ updater: true });
  t.after(() => h.dom.window.close());
  assert.equal(h.$("#studio").hidden, true);
  assert.ok(!h.calls.some((call) => call.path.startsWith("/api/updates")));
  await h.login();
  await until(() => !h.$("#check-updates").disabled);
  h.$("#check-updates").click();
  await until(() => !h.$("#update-release").hidden);
  const check = h.calls.find((call) => call.path === "/api/updates/check");
  assert.equal(check.options.method, "POST");
  assert.equal(check.options.headers["X-CSRF-Token"], "test-csrf");
  assert.match(h.$("#installed-version").textContent, /v0.1.0-alpha.7/);
  assert.equal(h.$("#update-release-notes").textContent, "<script>Not HTML</script>");
  assert.equal(h.$("#update-release-notes").children.length, 0);
  assert.match(h.$("#update-release-link").href, /^https:\/\/github\.com\//);
  h.release = { version: "v0.1.0-alpha.9", url: "https://github.com@bad.example/", notes: "Other release" };
  h.$("#check-updates").click();
  await until(() => h.$("#update-release-notes").textContent === "Other release");
  assert.equal(h.$("#update-release-link").hidden, true);
  assert.equal(h.$("#update-release-link").hasAttribute("href"), false);
  h.failUpdateCheck = true;
  h.$("#check-updates").click();
  await until(() => !h.$("#update-error").hidden);
  assert.match(h.$("#installed-version").textContent, /v0.1.0-alpha.7/);
  assert.match(h.$("#update-version").textContent, /v0.1.0-alpha.9/);
  h.$("#logout").click();
  await until(() => h.$("#studio").hidden);
  assert.equal(h.$("#update-release-notes").textContent, "");
});

test("installation needs a stopped model and confirmation; reconnected dashboard restores job state", async (t) => {
  const h = await harness({ updater: true });
  t.after(() => h.dom.window.close());
  await h.login();
  h.state = { ...h.state, phase: "ready", containers: { ...h.state.containers, vllm: "running" } };
  await h.tick();
  h.$("#check-updates").click();
  await until(() => !h.$("#update-release").hidden);
  assert.equal(h.$("#install-update").disabled, true);
  assert.match(h.$("#update-blocked").textContent, /Stop the model/);
  h.state = { ...h.state, phase: "idle", containers: { ...h.state.containers, vllm: "exited" } };
  await h.tick();
  h.window.confirm = () => false;
  h.$("#install-update").click();
  assert.ok(!h.calls.some((call) => call.path === "/api/updates"));
  h.window.confirm = (message) => message.includes("v0.1.0-alpha.8");
  h.$("#install-update").click();
  await until(() => h.$("#update-result").textContent.includes("Queued"));
  const start = h.calls.find((call) => call.path === "/api/updates");
  assert.deepEqual(JSON.parse(start.options.body), { version: "v0.1.0-alpha.8" });
  assert.equal(start.options.headers["X-CSRF-Token"], "test-csrf");
  assert.equal(h.$("[data-project=vllm] .start").disabled, true);
  assert.equal(h.$("#storage-controls").disabled, true);
  h.failUpdateStatus = true;
  await h.tick();
  assert.match(h.$("#updates-availability").textContent, /reconnect automatically/);
  assert.equal(h.$("[data-project=vllm] .start").disabled, true);
  h.failUpdateStatus = false;
  h.update.job = { ...h.update.job, phase: "rolled_back", busy: false };
  await h.tick();
  assert.match(h.$("#update-result").textContent, /Previous version restored/);
  assert.equal(h.$("[data-project=vllm] .start").disabled, false);

  const resumed = await harness({ updater: true, job: { ...h.update.job, phase: "preparing", busy: true } });
  t.after(() => resumed.dom.window.close());
  await resumed.login();
  await until(() => resumed.$("#update-result").textContent.includes("Preparing installation"));
  resumed.change("#language", "fi");
  assert.match(resumed.$("#update-result").textContent, /Valmistellaan asennusta/);
});

test("language changes immediately and survives a new page", async (t) => {
  const h = await harness({ savedLanguage: "unsupported" });
  t.after(() => h.dom.window.close());
  assert.equal(h.window.document.documentElement.lang, "en");
  assert.deepEqual([...h.$("#language").options].map(({ value }) => value), ["en", "sv", "de", "fi"]);
  const english = h.$("#login-form label").textContent;
  h.change("#language", "sv");
  const swedish = h.$("#login-form label").textContent;
  assert.equal(h.window.document.documentElement.lang, "sv");
  assert.notEqual(swedish, english);
  h.change("#language", "de");
  const german = h.$("#login-form label").textContent;
  assert.equal(h.window.document.documentElement.lang, "de");
  assert.notEqual(german, swedish);
  assert.notEqual(german, english);
  h.change("#language", "fi");
  assert.equal(h.window.document.documentElement.lang, "fi");
  const finnish = h.$("#login-form label").textContent;
  assert.match(finnish, /salasana/);
  assert.notEqual(finnish, german);
  const savedLanguage = h.window.localStorage.getItem("gpu-studio-language");
  assert.equal(savedLanguage, "fi");

  const reopened = await harness({ savedLanguage });
  t.after(() => reopened.dom.window.close());
  assert.equal(reopened.$("#language").value, "fi");
  assert.equal(reopened.window.document.documentElement.lang, "fi");
  assert.equal(reopened.$("#login-form label").textContent, finnish);
});

test("disk panel shows partial models, estimates space, and confirms deletion", async (t) => {
  const h = await harness(); t.after(() => h.dom.window.close()); await h.login();
  await until(() => h.$("#storage-summary").textContent.includes("8 GiB free"));
  assert.match(h.$("#stored-models").textContent, /Qwen\/old-model.*Partial/s);
  assert.equal(h.$("#automatic-eviction").checked, false);
  h.$("#automatic-eviction").click();
  await until(() => h.calls.some((call) => call.path === "/api/storage/policy"));
  assert.equal(JSON.parse(h.calls.find((call) => call.path === "/api/storage/policy").options.body).enabled, true);
  h.$("[data-project=vllm] .estimate-button").click();
  await until(() => h.$("[data-project=vllm] .storage-estimate").textContent.includes("11 GiB"));
  h.window.confirm = () => false;
  h.$("#stored-models button:last-child").click();
  assert.ok(!h.calls.some((call) => call.path === "/api/storage/delete"));
  h.window.confirm = () => true;
  await until(() => !h.$("#storage-controls").disabled);
  h.$("#stored-models button:last-child").click();
  await until(() => h.$("#stored-models").children.length === 0);
  const deletion = h.calls.find((call) => call.path === "/api/storage/delete");
  assert.equal(JSON.parse(deletion.options.body).repo, "Qwen/old-model");
  assert.equal(deletion.options.headers["X-CSRF-Token"], "test-csrf");
});

test("custom model is required; busy transition blocks duplicate start and stop", async (t) => {
  const h = await harness(); t.after(() => h.dom.window.close()); await h.login();
  h.change("#model-vllm", "custom");
  const input = h.$("[data-project=vllm] .custom-model");
  assert.equal(input.hidden, false);
  assert.equal(input.required, true);
  h.$("[data-project=vllm] .start").click();
  assert.equal(h.calls.filter((call) => call.path === "/api/start").length, 0);
  input.value = "Qwen/custom-model";
  let release;
  h.holdStart = new Promise((resolve) => { release = resolve; });
  h.$("[data-project=vllm] .start").click();
  h.$("[data-project=omni] .start").click();
  assert.equal(h.calls.filter((call) => call.path === "/api/start").length, 1);
  assert.equal(h.$("#stop").disabled, true);
  release();
  await until(() => h.$("#phase").textContent === "Downloading");
  assert.ok([...h.window.document.querySelectorAll(".start")].every((button) => button.disabled));
  const request = h.calls.find((call) => call.path === "/api/start");
  assert.equal(JSON.parse(request.options.body).custom_repo, "Qwen/custom-model");
  assert.equal(request.options.headers["X-CSRF-Token"], "test-csrf");
  h.state = { ...h.state, phase: "ready", busy: false, containers: { vllm: "running", omni: "exited", comfyui: "exited" } };
  await h.tick();
  assert.equal(h.$("[data-project=vllm]").classList.contains("active"), true);
  assert.equal(h.$("[data-project=omni] .start").disabled, false);
});

test("API examples use the active model, distinct keys, and real line breaks", async (t) => {
  const h = await harness(); t.after(() => h.dom.window.close()); await h.login();
  h.state = { ...h.state, phase: "ready", project: "vllm", context_length: 81088,
    model: { name: "My model", repo: "my/model" }, containers: { vllm: "running" } };
  await h.tick();
  h.$("#show-connections").click();
  await until(() => !h.$("#connections").hidden);
  assert.equal(h.$("#api-url").value, "http://localhost:8080/v1");
  assert.equal(h.$("#api-key").value, "test-key-vllm");
  assert.equal(h.$("#model-id").value, "my/model");
  assert.equal(h.$("#model-context").hidden, false);
  assert.match(h.$("#model-context").textContent, /81,088/);
  assert.match(h.$("#example").textContent, /my\/model/);
  assert.ok(h.$("#example").textContent.includes("\\\n"));
  assert.ok(!h.$("#example").textContent.includes("\\n"));
  h.change("#connection-project", "omni");
  assert.equal(h.$("#api-key").value, "test-key-omni");
  assert.equal(h.$("#model-id").value, "");
  assert.equal(h.$("#model-context").hidden, true);
  assert.equal(h.$("#copy-model-id").disabled, true);
  assert.match(h.$("#example").textContent, /images\/generations/);
  h.change("#connection-project", "comfyui");
  assert.equal(h.$("#api-url").value, "http://localhost:8080/comfy/");
  assert.equal(h.$("#model-id-field").hidden, true);
  assert.match(h.$("#example").textContent, /comfy\/system_stats/);
});

test("Model ID follows the ready model and can be copied or selected", async (t) => {
  const h = await harness(); t.after(() => h.dom.window.close()); await h.login();
  const values = [];
  h.window.navigator.clipboard = { writeText: async (value) => values.push(value) };
  h.$("#show-connections").click();
  await until(() => !h.$("#connections").hidden);
  const field = h.$("#model-id");
  const button = h.$("#copy-model-id");
  const status = h.$("#model-id-copy-status");
  assert.equal(field.value, "");
  assert.equal(button.disabled, true);
  h.state = { ...h.state, phase: "ready", project: "vllm", model: catalog.vllm[0], containers: { vllm: "running" } };
  await h.tick();
  button.click();
  await until(() => status.textContent === "Model ID copied.");
  assert.deepEqual(values, [catalog.vllm[0].repo]);

  h.state = { ...h.state, phase: "downloading", busy: true, model: { repo: "custom/model" } };
  await h.tick();
  assert.equal(field.value, "");
  assert.equal(button.disabled, true);
  assert.equal(status.textContent, "");
  h.state = { ...h.state, phase: "ready", busy: false };
  await h.tick();
  assert.equal(field.value, "custom/model");
  h.window.navigator.clipboard = undefined;
  h.window.document.execCommand = () => { throw new Error("Copy unavailable"); };
  button.click();
  assert.equal(h.window.document.activeElement, field);
  assert.equal(field.selectionStart, 0);
  assert.equal(field.selectionEnd, "custom/model".length);
  await h.tick();
  assert.match(status.textContent, /Model ID selected/);
  assert.equal(field.selectionEnd, "custom/model".length);

  h.$("#logout").click();
  await until(() => !h.$("#login-view").hidden);
  assert.equal(field.value, "");
  assert.equal(status.textContent, "");
});

test("errors and logs render as text; logout clears connection details and logs", async (t) => {
  const h = await harness(); t.after(() => h.dom.window.close()); await h.login();
  h.state = { ...h.state, phase: "error", error: "<img src=x onerror=alert(1)>" };
  await h.tick();
  assert.equal(h.$("#status-error").children.length, 0);
  h.$("#refresh-logs").click();
  await until(() => h.$("#log-output").textContent.includes("untrusted log"));
  assert.equal(h.$("#log-output").children.length, 0);
  h.$("#show-connections").click();
  await until(() => h.$("#api-key").value.length > 0);
  h.$("#logout").click();
  await until(() => !h.$("#login-view").hidden);
  assert.equal(h.$("#studio").hidden, true);
  assert.equal(h.$("#api-key").value, "");
  assert.equal(h.$("#api-url").value, "");
  assert.equal(h.$("#example").textContent, "");
  assert.ok(!h.$("#log-output").textContent.includes("untrusted log"));
});

test("failed start restores controls for retry", async (t) => {
  const h = await harness(); t.after(() => h.dom.window.close()); await h.login();
  h.failStart = true;
  h.$("[data-project=vllm] .start").click();
  await until(() => !h.$("#feedback").hidden);
  assert.equal(h.$("[data-project=vllm] .start").disabled, false);
  h.failStart = false;
  h.$("[data-project=vllm] .start").click();
  await until(() => h.$("#phase").textContent === "Downloading");
});

test("demo is clearly marked and never advertises a working ComfyUI editor", async (t) => {
  const h = await harness({ demo: true }); t.after(() => h.dom.window.close()); await h.login();
  assert.equal(h.$("#demo-notice").hidden, false);
  assert.equal(h.$("#hf-warning").hidden, true);
  h.state = { ...h.state, phase: "ready", project: "comfyui", model: catalog.comfyui[0], containers: { comfyui: "running" } };
  await h.tick();
  assert.equal(h.$("#open-comfy").hidden, true);
  assert.equal(h.$("#comfy-demo-note").hidden, false);
});

test("real ComfyUI ready state exposes editor link and stop returns to idle", async (t) => {
  const h = await harness(); t.after(() => h.dom.window.close()); await h.login();
  h.state = { ...h.state, phase: "ready", project: "comfyui", model: catalog.comfyui[0], containers: { comfyui: "running" } };
  await h.tick();
  assert.equal(h.$("#open-comfy").hidden, false);
  assert.equal(h.$("#open-comfy").getAttribute("href"), "/comfy/");
  assert.equal(h.$("#demo-notice").hidden, true);
  h.$("#stop").click();
  await until(() => h.$("#phase").textContent === "Idle");
  assert.equal(h.$("#open-comfy").hidden, true);
});

test("connection response arriving after logout cannot restore API keys", async (t) => {
  const h = await harness(); t.after(() => h.dom.window.close()); await h.login();
  let release;
  h.holdConnections = new Promise((resolve) => { release = resolve; });
  h.$("#show-connections").click();
  h.$("#logout").click();
  await until(() => !h.$("#login-view").hidden);
  release();
  await new Promise((resolve) => setTimeout(resolve, 20));
  assert.equal(h.$("#api-key").value, "");
  assert.equal(h.$("#api-url").value, "");
  assert.equal(h.$("#connections").hidden, true);
});

test("repeated login submission sends only one request while pending", async (t) => {
  const h = await harness(); t.after(() => h.dom.window.close());
  let release;
  h.holdLogin = new Promise((resolve) => { release = resolve; });
  h.$("#password").value = "local-test-password";
  for (let i = 0; i < 3; i++) {
    h.$("#login-form").dispatchEvent(new h.window.Event("submit", { cancelable: true }));
  }
  assert.equal(h.calls.filter((call) => call.path === "/api/login").length, 1);
  assert.equal(h.$("#login-form button").disabled, true);
  release();
  await until(() => !h.$("#studio").hidden);
  await until(() => !h.$("#login-form button").disabled);
});
