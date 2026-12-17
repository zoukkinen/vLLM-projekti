"use strict";
const $ = (selector) => document.querySelector(selector);
let csrf = "";
let catalog = {};
let connections = null;
let lastStatus = null;
let polling = false;
let actionPending = false;
let demoMode = false;
let loginPending = false;
let storageData = null;
let storagePending = false;
let storageRefreshed = 0;
let updateStatus = null;
let updateRelease;
let updateRequest = null;
let updateError = null;
let updatePolling = false;
let updateGeneration = 0;
let updateStartUnconfirmed = false;
let initialCommit = null;

const dynamicText = new Map();

function setText(element, render) {
  dynamicText.set(element, render);
  element.textContent = render();
}

function clearText(element) {
  dynamicText.delete(element);
  element.textContent = "";
}

class InterfaceError extends Error {
  constructor(key, params, fallback) {
    super(fallback);
    this.key = key;
    this.params = params;
  }

  localizedMessage() {
    return translate(this.key, this.params, this.message);
  }
}

function errorText(error) {
  return error instanceof InterfaceError ? error.localizedMessage() : translate("request_failed");
}

function feedback(render) {
  setText($("#feedback"), render);
  $("#feedback").hidden = false;
  clearTimeout(feedback.timer);
  feedback.timer = setTimeout(() => { $("#feedback").hidden = true; }, 9000);
}

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {
      ...options,
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf, ...options.headers },
    });
  } catch {
    throw new InterfaceError("network_error");
  }
  let data;
  try { data = await response.json(); } catch { throw new InterfaceError("invalid_response"); }
  if (!response.ok) {
    if (response.status === 401 && path !== "/api/login") showLogin();
    throw new InterfaceError(data.error_key || (typeof data.detail === "string" ? null : "request_failed"),
      data.error_params, typeof data.detail === "string" ? data.detail : undefined);
  }
  return data;
}

function showLogin() {
  csrf = "";
  connections = null;
  lastStatus = null;
  storageData = null;
  storageRefreshed = 0;
  updateStatus = null;
  updateRelease = undefined;
  updateRequest = null;
  updateError = null;
  updateStartUnconfirmed = false;
  initialCommit = null;
  updateGeneration++;
  dynamicText.clear();
  $("#storage-panel").hidden = true;
  $("#storage-details").open = false;
  $("#stored-models").replaceChildren();
  $("#storage-summary").textContent = "";
  $("#storage-notice").textContent = "";
  document.querySelectorAll(".storage-estimate").forEach((item) => { item.hidden = true; });
  $("#connections").hidden = true;
  $("#api-key").value = "";
  $("#api-url").value = "";
  $("#model-id").value = "";
  $("#copy-model-id").disabled = true;
  clearText($("#model-id-copy-status"));
  $("#model-context").hidden = true;
  $("#model-context").textContent = "";
  $("#example").textContent = "";
  $("#log-output").dataset.i18n = "log_prompt";
  $("#log-output").textContent = translate("log_prompt");
  $("#status-error").textContent = "";
  renderUpdates();
  $("#show-connections").textContent = translate("show_connections");
  $("#feedback").hidden = true;
  document.querySelectorAll(".custom-model").forEach((input) => { input.value = ""; });
  $("#studio").hidden = true;
  $("#logout").hidden = true;
  $("#login-view").hidden = false;
}

async function showStudio() {
  const data = await api("/api/catalog");
  catalog = data.models;
  demoMode = data.demo === true;
  document.querySelectorAll(".estimate-button").forEach((button) => { button.hidden = demoMode; });
  $("#storage-panel").hidden = demoMode;
  $("#demo-notice").hidden = !demoMode;
  $("#hf-warning").hidden = demoMode || data.hf_token_set;
  document.querySelectorAll(".card").forEach((card) => {
    const project = card.dataset.project;
    const select = card.querySelector("select");
    select.replaceChildren();
    catalog[project].forEach((model) => select.add(new Option(modelName(model), model.id)));
    if (project !== "comfyui") select.add(new Option(translate("custom_model"), "custom"));
    updateNote(card);
  });
  $("#login-view").hidden = true;
  $("#studio").hidden = false;
  $("#logout").hidden = false;
  $("#feedback").hidden = true;
  await refreshDashboard();
}

function updateNote(card) {
  const project = card.dataset.project;
  const id = card.querySelector("select").value;
  const custom = card.querySelector(".custom-model");
  if (custom) {
    custom.hidden = id !== "custom";
    custom.required = id === "custom";
  }
  const model = catalog[project]?.find((item) => item.id === id);
  card.querySelector(".model-note").textContent = id === "custom"
    ? translate("custom_note")
    : localizedModelField(model, "note");
}

function localizedModelField(model, field) {
  const fallback = model?.[field] || "";
  if (!model?.id || language === "en") return fallback;
  const category = field === "name" ? "model" : field;
  const modelKey = model.id.replaceAll("-", "_");
  return translate(category + "_" + modelKey, {}, fallback);
}

function modelName(model) { return localizedModelField(model, "name"); }

const names = { vllm: "vLLM", omni: "vLLM-Omni", comfyui: "ComfyUI" };

function renderStatus(status) {
  $("#phase").textContent = translate("phase_" + status.phase, {}, status.phase);
  $("#status-title").textContent = status.project
    ? `${names[status.project]} · ${modelName(status.model)}` : translate("waiting_for_model");
  $("#status-message").textContent = translate(status.message_key, status.message_params, status.message || "");
  $("#status-error").hidden = !status.error;
  $("#status-error").textContent = translate(status.error_key, status.error_params, status.error || "");
  $("#open-comfy").hidden = demoMode || status.project !== "comfyui" || status.phase !== "ready";
  $("#comfy-demo-note").hidden = !demoMode || status.project !== "comfyui" || status.phase !== "ready";
  document.querySelectorAll(".card").forEach((card) => {
    card.classList.toggle("active", status.project === card.dataset.project && status.phase === "ready");
    const state = status.containers[card.dataset.project] || "unknown";
    card.querySelector(".container-state").textContent = translate("container_" + state, {}, state);
  });
}

function renderControls() {
  const maintenance = updateBlocksMutations();
  const busy = actionPending || lastStatus?.busy === true || maintenance;
  document.querySelectorAll(".start").forEach((button) => { button.disabled = busy; });
  document.querySelectorAll(".estimate-button").forEach((button) => { button.disabled = maintenance; });
  $("#stop").disabled = busy || lastStatus?.phase === "idle";
  $("#storage-controls").disabled = busy || storagePending || !storageData;
  $("#refresh-storage").disabled = storagePending;
  renderUpdates();
}

async function refreshStatus() {
  if (!csrf || polling) return;
  polling = true;
  try {
    const status = await api("/api/status");
    if (!csrf) return;
    const finished = lastStatus?.busy && !status.busy;
    lastStatus = status;
    renderStatus(status);
    renderControls();
    if (connections) updateConnection();
    if (!demoMode && (finished || Date.now() - storageRefreshed >= 30000)) refreshStorage();
  } catch (error) {
    if (!updateBlocksMutations()) feedback(() => errorText(error));
  }
  finally { polling = false; }
}

function updateBlocksMutations() {
  return updateRequest === "start" || updateStartUnconfirmed || updateStatus?.job?.busy === true ||
    (updateStatus?.configured === true && !updateStatus.available);
}

function modelIsStopped() {
  const stopped = ["missing", "created", "exited", "dead"];
  return lastStatus && !lastStatus.busy && !actionPending && !storagePending &&
    Object.keys(names).every((project) => stopped.includes(lastStatus.containers?.[project]));
}

function safeReleaseLink(release) {
  try {
    const url = new URL(release.url);
    const path = url.pathname.split("/");
    if (url.origin === "https://github.com" && !url.username && !url.password && !url.search && !url.hash &&
      path.length === 6 && /^[A-Za-z0-9_.-]+$/.test(path[1]) && /^[A-Za-z0-9_.-]+$/.test(path[2]) &&
      path[3] === "releases" && path[4] === "tag" && path[5] === release.version) return url.href;
  } catch { /* Leave the link hidden when delivery metadata has no valid URL. */ }
  return null;
}

function updateText(selector, text) {
  const element = $(selector);
  if (element.textContent !== text) element.textContent = text;
}

function renderUpdates() {
  const { installed, configured, available, job } = updateStatus || {};
  updateText("#installed-version", installed?.version
    ? translate("installed_version", { version: installed.version }) : translate("installed_version_unknown"));
  let availability = "";
  if (updateStatus && !available) {
    availability = translate(configured ? "updater_disconnected" : "updater_not_configured");
  } else if (updateRequest === "check") {
    availability = translate("checking_updates");
  } else if (available && updateRelease === null) {
    availability = translate("no_compatible_update");
  }
  updateText("#updates-availability", availability);
  $("#check-updates").disabled = !available || Boolean(updateRequest) || updateBlocksMutations();
  $("#update-release").hidden = !updateRelease;
  updateText("#update-version", updateRelease ? translate("available_version", { version: updateRelease.version }) : "");
  const safeLink = updateRelease ? safeReleaseLink(updateRelease) : null;
  const link = $("#update-release-link");
  if (safeLink) link.href = safeLink;
  else link.removeAttribute("href");
  link.hidden = !safeLink;
  const notes = $("#update-release-notes");
  updateText("#update-release-notes", updateRelease?.notes || "");
  notes.hidden = !notes.textContent;
  const canInstall = Boolean(updateRelease && available && !updateRequest && !updateBlocksMutations());
  $("#install-update").disabled = !canInstall || !modelIsStopped();
  updateText("#update-blocked", canInstall && !modelIsStopped() ? translate("stop_model_before_update") : "");
  const progress = job && translate("update_phase_" + job.phase, {}, translate("update_phase_unknown"));
  updateText("#update-result", job ? translate("update_job_result", { version: job.version, progress, id: job.id }) : "");
  const error = updateError ? errorText(updateError)
    : job?.error ? translate(job.error, {}, translate("update_job_error")) : "";
  updateText("#update-error", error);
  $("#update-error").hidden = !error;
}

function acceptUpdateStatus(result) {
  updateStatus = {
    ...result,
    job: result.available || result.job ? result.job : updateStatus?.job,
  };
  if (Object.hasOwn(result, "release")) updateRelease = result.release;
  if (result.available) {
    if (updateStartUnconfirmed && result.job) updateError = null;
    updateStartUnconfirmed = false;
  }
  const { installed, job } = updateStatus;
  if (!initialCommit) initialCommit = installed?.commit;
  if (job?.phase === "complete" && updateRelease?.version === installed?.version) updateRelease = null;
  renderControls();
  if (result.available && job?.phase === "complete" && installed?.commit && installed.commit !== initialCommit) {
    initialCommit = installed.commit;
    location.reload();
  }
}

async function refreshUpdates() {
  if (!csrf || updatePolling || updateRequest) return;
  const session = csrf;
  const generation = updateGeneration;
  updatePolling = true;
  try {
    const result = await api("/api/updates/status");
    if (session === csrf && generation === updateGeneration) acceptUpdateStatus(result);
  } catch {
    if (session === csrf && generation === updateGeneration && updateStatus?.configured) {
      acceptUpdateStatus({ ...updateStatus, available: false });
    }
  } finally { updatePolling = false; }
}

function refreshDashboard() {
  return Promise.all([refreshStatus(), refreshUpdates()]);
}

async function requestUpdate(action, version) {
  const session = csrf;
  updateGeneration++;
  updateRequest = action;
  updateError = null;
  renderControls();
  try {
    const path = action === "check" ? "/api/updates/check" : "/api/updates";
    const options = action === "check" ? { method: "POST" } : { method: "POST", body: JSON.stringify({ version }) };
    const result = await api(path, options);
    if (session === csrf) acceptUpdateStatus(result);
  } catch (error) {
    if (session === csrf) {
      updateError = error;
      if (action === "start" && ["network_error", "invalid_response"].includes(error.key)) {
        updateStartUnconfirmed = true;
      }
    }
  } finally {
    if (session === csrf) {
      updateRequest = null;
      renderControls();
    }
  }
}

$("#check-updates").addEventListener("click", () => {
  if (csrf && !$("#check-updates").disabled) requestUpdate("check");
});
$("#install-update").addEventListener("click", () => {
  if (!csrf || $("#install-update").disabled) return;
  const version = updateRelease.version;
  if (window.confirm(translate("confirm_update", { version }))) requestUpdate("start", version);
});

$("#login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (loginPending) return;
  loginPending = true;
  const button = event.currentTarget.querySelector("button");
  button.disabled = true;
  try {
    const result = await api("/api/login", { method: "POST", body: JSON.stringify({ password: $("#password").value }) });
    csrf = result.csrf;
    $("#password").value = "";
    await showStudio();
  } catch (error) { feedback(() => errorText(error)); }
  finally { loginPending = false; button.disabled = false; }
});

$("#logout").addEventListener("click", async () => {
  try { await api("/api/logout", { method: "POST" }); showLogin(); }
  catch (error) { feedback(() => errorText(error)); }
});

function selectedModel(card) {
  const body = { project: card.dataset.project, model_id: card.querySelector("select").value };
  if (body.model_id === "custom") {
    const input = card.querySelector(".custom-model");
    input.value = input.value.trim();
    if (!input.reportValidity()) return null;
    body.custom_repo = input.value;
  }
  return body;
}

document.querySelectorAll(".card").forEach((card) => {
  const estimate = document.createElement("p");
  estimate.className = "muted storage-estimate";
  estimate.hidden = true;
  estimate.setAttribute("role", "status");
  const estimateButton = document.createElement("button");
  estimateButton.type = "button";
  estimateButton.className = "quiet estimate-button";
  estimateButton.dataset.i18n = "estimate";
  card.querySelector(".model-note").after(estimateButton, estimate);
  let generation = 0;
  function clearEstimate() {
    generation++;
    estimate.hidden = true;
    clearText(estimate);
  }
  card.querySelector("select").addEventListener("change", () => { updateNote(card); clearEstimate(); });
  card.querySelector(".custom-model")?.addEventListener("input", clearEstimate);
  estimateButton.addEventListener("click", async () => {
    const body = selectedModel(card);
    if (!body) return;
    const session = csrf;
    const request = ++generation;
    estimate.hidden = false;
    setText(estimate, () => translate("checking_files"));
    try {
      const result = await api("/api/storage/estimate", { method: "POST", body: JSON.stringify(body) });
      if (session !== csrf || request !== generation) return;
      setText(estimate, () => {
        const parts = [translate("estimate_download", { size: formatSize(result.download_bytes) })];
        if (result.copy_bytes) parts.push(translate("estimated_copy", { size: formatSize(result.copy_bytes) }));
        const space = result.shortage_bytes
          ? translate("estimated_shortage", { size: formatSize(result.shortage_bytes) }) : translate("estimated_enough");
        const candidates = result.candidates.length
          ? translate("estimated_candidates", { models: formatList(result.candidates) }) : "";
        return [parts.join(" · ") + ".", space, candidates].filter(Boolean).join(" ");
      });
    } catch (error) {
      if (session === csrf && request === generation) setText(estimate, () => errorText(error));
    }
  });
  card.querySelector(".start").addEventListener("click", async () => {
    if (actionPending || lastStatus?.busy || updateBlocksMutations()) return;
    const body = selectedModel(card);
    if (!body) return;
    actionPending = true;
    renderControls();
    try {
      await api("/api/start", { method: "POST", body: JSON.stringify(body) });
      await refreshStatus();
    }
    catch (error) { feedback(() => errorText(error)); }
    finally { actionPending = false; renderControls(); }
  });
});

function formatSize(bytes) {
  const gib = bytes >= 1024 ** 3;
  const value = bytes / (gib ? 1024 ** 3 : 1024 ** 2);
  return `${value.toLocaleString(language, { maximumFractionDigits: 1 })} ${gib ? "GiB" : "MiB"}`;
}

function formatList(items) {
  return new Intl.ListFormat(language).format(items);
}

function renderStorage(data) {
  if (!data.available) {
    $("#storage-panel").hidden = true;
    return;
  }
  storageData = data;
  $("#storage-summary").textContent = data.volumes.map((disk) => translate("disk_summary", {
    labels: formatList(disk.labels), free: formatSize(disk.free), total: formatSize(disk.total), models: formatSize(disk.models),
  })).join(" | ");
  $("#automatic-eviction").checked = data.automatic;
  const rows = data.models.map((model) => {
    const row = document.createElement("li");
    const name = document.createElement("strong");
    name.textContent = model.repo;
    const info = document.createElement("p");
    const infoParts = [translate("stored_" + model.status, {}, model.status)];
    if (model.protected && model.status !== "active") infoParts.push(translate("protected"));
    infoParts.push(translate("cache_size", { size: formatSize(model.hf_bytes) }));
    if (model.comfy_bytes) infoParts.push(`ComfyUI ${formatSize(model.comfy_bytes)}`);
    if (model.last_used) {
      const date = new Date(model.last_used * 1000).toLocaleString(language);
      infoParts.push(translate("used_on", { date }));
    }
    info.textContent = infoParts.join(" · ");
    info.className = "muted";
    const actions = document.createElement("div");
    actions.className = "storage-actions";
    const pin = document.createElement("button");
    pin.type = "button";
    pin.className = "quiet";
    pin.textContent = model.pinned ? translate("unpin") : translate("pin");
    pin.addEventListener("click", () => changeStorage("pin", { repo: model.repo, pinned: !model.pinned }));
    actions.append(pin);
    if (model.deletable) {
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "quiet";
      remove.textContent = translate("delete_weights");
      remove.addEventListener("click", () => {
        if (window.confirm(translate("confirm_delete", { repo: model.repo, size: formatSize(model.reclaimable) }))) {
          changeStorage("delete", { repo: model.repo });
        }
      });
      actions.append(remove);
    }
    row.append(name, info, actions);
    return row;
  });
  $("#stored-models").replaceChildren(...rows);
  const removed = data.removed[0];
  $("#storage-notice").textContent = [
    !rows.length && translate("empty_cache"),
    data.unknown_comfy_bytes > 0 && translate("other_comfy", { size: formatSize(data.unknown_comfy_bytes) }),
    removed && translate(removed.automatic ? "last_evicted" : "last_removed", { repo: removed.repo }),
  ].filter(Boolean).join(" ");
  renderControls();
}

async function loadStorage(action, body) {
  if (!csrf || demoMode || storagePending) return;
  const session = csrf;
  storagePending = true;
  storageRefreshed = Date.now();
  renderControls();
  try {
    const data = body
      ? await api("/api/storage/" + action, { method: "POST", body: JSON.stringify(body) })
      : await api("/api/storage");
    if (session === csrf) {
      clearText($("#storage-summary"));
      renderStorage(data);
    }
  } catch (error) {
    if (session === csrf) {
      if (storageData) $("#automatic-eviction").checked = storageData.automatic;
      setText($("#storage-summary"), () => errorText(error));
    }
  } finally { storagePending = false; renderControls(); }
}

function refreshStorage() { return loadStorage(); }
function changeStorage(action, body) {
  if (!updateBlocksMutations()) return loadStorage(action, body);
}
$("#refresh-storage").addEventListener("click", refreshStorage);
$("#automatic-eviction").addEventListener("change", (event) => {
  changeStorage("policy", { enabled: event.currentTarget.checked });
});

$("#stop").addEventListener("click", async () => {
  if (actionPending || lastStatus?.busy || updateBlocksMutations()) return;
  actionPending = true;
  renderControls();
  try { await api("/api/stop", { method: "POST" }); await refreshStatus(); }
  catch (error) { feedback(() => errorText(error)); }
  finally { actionPending = false; renderControls(); }
});

function updateConnection() {
  const project = $("#connection-project").value;
  const info = connections[project];
  const base = location.origin + info.path;
  $("#api-url").value = base;
  $("#api-key").value = info.key;
  const activeModel = lastStatus?.project === project ? lastStatus.model?.repo : "";
  const modelId = lastStatus?.phase === "ready" && !lastStatus.busy ? activeModel || "" : "";
  $("#model-id-field").hidden = project === "comfyui";
  if ($("#model-id").value !== modelId) {
    $("#model-id").value = modelId;
    clearText($("#model-id-copy-status"));
  }
  $("#copy-model-id").disabled = !modelId;
  const context = modelId ? lastStatus?.context_length : null;
  $("#model-context").hidden = !context;
  $("#model-context").textContent = context ? translate("context_limit", { tokens: context }) : "";
  const repo = activeModel || catalog[project][0]?.repo;
  let endpoint, payload;
  if (project === "vllm") {
    endpoint = base + "/chat/completions";
    payload = { model: repo, messages: [{ role: "user", content: translate("chat_example") }], max_tokens: 100 };
    $("#connection-help").textContent = translate("chat_help");
  } else if (project === "omni") {
    endpoint = base + "/images/generations";
    payload = { model: repo, prompt: translate("image_example"), size: "1024x1024", n: 1, response_format: "b64_json" };
    $("#connection-help").textContent = translate("image_help");
  } else {
    endpoint = base + "system_stats";
    $("#connection-help").textContent = translate("comfy_help");
    $("#example").textContent = `curl '${endpoint}' \\\n  -H 'Authorization: Bearer ${info.key}'`;
    return;
  }
  $("#example").textContent = `curl '${endpoint}' \\\n  -H 'Authorization: Bearer ${info.key}' \\\n  -H 'Content-Type: application/json' \\\n  -d '${JSON.stringify(payload, null, 2)}'`;
}

$("#show-connections").addEventListener("click", async () => {
  try {
    const session = csrf;
    if (!connections) {
      const result = await api("/api/connections");
      if (!csrf || csrf !== session) return;
      connections = result;
    }
    $("#connections").hidden = !$("#connections").hidden;
    $("#show-connections").textContent = $("#connections").hidden ? translate("show_connections") : translate("hide_connections");
    updateConnection();
  } catch (error) { feedback(() => errorText(error)); }
});
$("#connection-project").addEventListener("change", updateConnection);
$("#copy-model-id").addEventListener("click", async () => {
  const field = $("#model-id");
  const value = field.value;
  const session = csrf;
  if (!value) return;
  const status = $("#model-id-copy-status");
  try {
    await navigator.clipboard.writeText(value);
  } catch {
    if (csrf !== session || field.value !== value) return;
    field.focus();
    field.select();
    let copied = false;
    try { copied = document.execCommand?.("copy"); } catch { /* Leave the value selected. */ }
    if (!copied) {
      setText(status, () => translate("model_id_selected"));
      return;
    }
  }
  if (csrf === session && field.value === value) setText(status, () => translate("model_id_copied"));
});
$("#copy-example").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("#example").textContent); }
  catch {
    const range = document.createRange();
    range.selectNodeContents($("#example"));
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    feedback(() => translate("example_selected"));
  }
});
$("#refresh-logs").addEventListener("click", async () => {
  try {
    const session = csrf;
    const result = await api("/api/logs/" + $("#log-project").value);
    if (csrf && csrf === session) {
      delete $("#log-output").dataset.i18n;
      $("#log-output").textContent = result.logs;
    }
  }
  catch (error) { feedback(() => errorText(error)); }
});

setLanguage(storedLanguage());
$("#language").addEventListener("change", (event) => {
  saveLanguage(event.currentTarget.value);
  document.querySelectorAll(".card").forEach((card) => {
    const models = catalog[card.dataset.project] || [];
    for (const option of card.querySelector("select").options) {
      const model = models.find((item) => item.id === option.value);
      option.textContent = model ? modelName(model) : translate("custom_model");
    }
    updateNote(card);
  });
  $("#show-connections").textContent = translate($("#connections").hidden ? "show_connections" : "hide_connections");
  if (lastStatus) renderStatus(lastStatus);
  if (connections) updateConnection();
  if (storageData) renderStorage(storageData);
  renderUpdates();
  for (const [element, render] of dynamicText) element.textContent = render();
});

(async () => {
  try { csrf = (await api("/api/session")).csrf; await showStudio(); }
  catch { showLogin(); }
})();
setInterval(refreshDashboard, 3000);
