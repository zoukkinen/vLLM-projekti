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

function feedback(message) {
  $("#feedback").textContent = message;
  $("#feedback").hidden = false;
  clearTimeout(feedback.timer);
  feedback.timer = setTimeout(() => { $("#feedback").hidden = true; }, 9000);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf, ...options.headers },
  });
  let data;
  try { data = await response.json(); } catch { throw new Error("Palvelin palautti virheellisen vastauksen."); }
  if (!response.ok) {
    if (response.status === 401 && path !== "/api/login") showLogin();
    throw new Error(typeof data.detail === "string" ? data.detail : "Pyyntö epäonnistui.");
  }
  return data;
}

function showLogin() {
  csrf = "";
  connections = null;
  lastStatus = null;
  storageData = null;
  storageRefreshed = 0;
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
  $("#model-id-copy-status").textContent = "";
  $("#model-context").hidden = true;
  $("#model-context").textContent = "";
  $("#example").textContent = "";
  $("#log-output").textContent = "Valitse ympäristö ja päivitä loki.";
  $("#status-error").textContent = "";
  $("#show-connections").textContent = "Näytä yhteystiedot";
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
    catalog[project].forEach((model) => select.add(new Option(model.name, model.id)));
    if (project !== "comfyui") select.add(new Option("Oma Hugging Face -malli…", "custom"));
    updateNote(card);
  });
  $("#login-view").hidden = true;
  $("#studio").hidden = false;
  $("#logout").hidden = false;
  $("#feedback").hidden = true;
  await refreshStatus();
}

function updateNote(card) {
  const project = card.dataset.project;
  const id = card.querySelector("select").value;
  const custom = card.querySelector(".custom-model");
  if (custom) {
    custom.hidden = id !== "custom";
    custom.required = id === "custom";
  }
  card.querySelector(".model-note").textContent = id === "custom"
    ? "Vain tämän ympäristön tukema safetensors-julkaisu. Yhteensopivuutta tai muistinkulutusta ei tarkisteta etukäteen."
    : catalog[project].find((model) => model.id === id)?.note || "";
}

const phaseNames = { idle: "Valmiina kokeiluun", checking: "Tarkistetaan levytilaa", stopping: "Pysäytetään", downloading: "Ladataan", starting: "Käynnistetään", ready: "Käyttövalmis", error: "Tarkista tilanne" };
const names = { vllm: "vLLM", omni: "vLLM-Omni", comfyui: "ComfyUI" };
const containerNames = { running: "Käynnissä", exited: "Pysäytetty", created: "Valmis käynnistettäväksi", missing: "Luodaan käynnistettäessä", paused: "Tauolla", restarting: "Käynnistyy uudelleen" };

function renderControls() {
  const busy = actionPending || lastStatus?.busy === true;
  document.querySelectorAll(".start").forEach((button) => { button.disabled = busy; });
  $("#stop").disabled = busy || lastStatus?.phase === "idle";
  $("#storage-controls").disabled = busy || storagePending || !storageData;
  $("#refresh-storage").disabled = storagePending;
}

async function refreshStatus() {
  if (!csrf || polling) return;
  polling = true;
  try {
    const status = await api("/api/status");
    if (!csrf) return;
    const finished = lastStatus?.busy && !status.busy;
    lastStatus = status;
    $("#phase").textContent = phaseNames[status.phase] || status.phase;
    $("#status-title").textContent = status.project
      ? `${names[status.project]} · ${status.model?.name || ""}` : "GPU odottaa seuraavaa ideaa";
    $("#status-message").textContent = status.message;
    $("#status-error").hidden = !status.error;
    $("#status-error").textContent = status.error || "";
    $("#open-comfy").hidden = demoMode || status.project !== "comfyui" || status.phase !== "ready";
    $("#comfy-demo-note").hidden = !demoMode || status.project !== "comfyui" || status.phase !== "ready";
    document.querySelectorAll(".card").forEach((card) => {
      card.classList.toggle("active", status.project === card.dataset.project && status.phase === "ready");
      const state = status.containers[card.dataset.project] || "unknown";
      card.querySelector(".container-state").textContent = containerNames[state] || state;
    });
    renderControls();
    if (connections) updateConnection();
    if (!demoMode && (finished || Date.now() - storageRefreshed >= 30000)) refreshStorage();
  } catch (error) { feedback(error.message); }
  finally { polling = false; }
}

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
  } catch (error) { feedback(error.message); }
  finally { loginPending = false; button.disabled = false; }
});

$("#logout").addEventListener("click", async () => {
  try { await api("/api/logout", { method: "POST" }); showLogin(); }
  catch (error) { feedback(error.message); }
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
  estimateButton.textContent = "Arvioi lataustila";
  card.querySelector(".model-note").after(estimateButton, estimate);
  let generation = 0;
  function clearEstimate() {
    generation++;
    estimate.hidden = true;
    estimate.textContent = "";
  }
  card.querySelector("select").addEventListener("change", () => { updateNote(card); clearEstimate(); });
  card.querySelector(".custom-model")?.addEventListener("input", clearEstimate);
  estimateButton.addEventListener("click", async () => {
    const body = selectedModel(card);
    if (!body) return;
    const session = csrf;
    const request = ++generation;
    estimate.hidden = false;
    estimate.textContent = "Tarkistetaan tiedostokokoja…";
    try {
      const result = await api("/api/storage/estimate", { method: "POST", body: JSON.stringify(body) });
      if (session !== csrf || request !== generation) return;
      const copy = result.copy_bytes ? ` · ComfyUI-kopio ${formatSize(result.copy_bytes)}` : "";
      const space = result.shortage_bytes ? ` Tilaa puuttuu ${formatSize(result.shortage_bytes)}.` : " Levytila riittää.";
      const candidates = result.candidates.length ? ` Tilan voisi vapauttaa poistamalla ${result.candidates.join(", ")}.` : "";
      estimate.textContent = `Ladattavaa ${formatSize(result.download_bytes)}${copy}.${space}${candidates}`;
    } catch (error) {
      if (session === csrf && request === generation) estimate.textContent = error.message;
    }
  });
  card.querySelector(".start").addEventListener("click", async () => {
    if (actionPending || lastStatus?.busy) return;
    const body = selectedModel(card);
    if (!body) return;
    actionPending = true;
    renderControls();
    try {
      await api("/api/start", { method: "POST", body: JSON.stringify(body) });
      await refreshStatus();
    }
    catch (error) { feedback(error.message); }
    finally { actionPending = false; renderControls(); }
  });
});

function formatSize(bytes) {
  const gib = bytes >= 1024 ** 3;
  const value = bytes / (gib ? 1024 ** 3 : 1024 ** 2);
  return `${value.toLocaleString("fi-FI", { maximumFractionDigits: 1 })} ${gib ? "GiB" : "MiB"}`;
}

function renderStorage(data) {
  if (!data.available) {
    $("#storage-panel").hidden = true;
    return;
  }
  storageData = data;
  $("#storage-summary").textContent = data.volumes.map((disk) =>
    `${disk.labels.join(" ja ")}: ${formatSize(disk.free)} vapaana / ${formatSize(disk.total)} · mallit ${formatSize(disk.models)}`
  ).join(" | ");
  $("#automatic-eviction").checked = data.automatic;
  const statusNames = { active: "Käytössä", ready: "Valmis", partial: "Keskeneräinen", unknown: "Tila tarkistamatta" };
  const rows = data.models.map((model) => {
    const row = document.createElement("li");
    const name = document.createElement("strong");
    name.textContent = model.repo;
    const info = document.createElement("p");
    const lastUsed = model.last_used ? ` · Käytetty ${new Date(model.last_used * 1000).toLocaleString("fi-FI")}` : "";
    const comfy = model.comfy_bytes ? ` · ComfyUI ${formatSize(model.comfy_bytes)}` : "";
    const protectedLabel = model.protected && model.status !== "active" ? " · Suojattu" : "";
    info.textContent = `${statusNames[model.status]}${protectedLabel} · Välimuisti ${formatSize(model.hf_bytes)}${comfy}${lastUsed}`;
    info.className = "muted";
    const actions = document.createElement("div");
    actions.className = "storage-actions";
    const pin = document.createElement("button");
    pin.type = "button";
    pin.className = "quiet";
    pin.textContent = model.pinned ? "Poista säilytysmerkintä" : "Säilytä aina";
    pin.addEventListener("click", () => changeStorage("pin", { repo: model.repo, pinned: !model.pinned }));
    actions.append(pin);
    if (model.deletable) {
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "quiet";
      remove.textContent = "Poista mallipainot";
      remove.addEventListener("click", () => {
        if (window.confirm(`Poistetaanko mallin ${model.repo} ladatut revisiot ja hallinnan mallikopiot? Tilaa vapautuu arviolta ${formatSize(model.reclaimable)}.`)) {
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
    !rows.length && "Välimuistissa ei ole malleja.",
    data.unknown_comfy_bytes > 0 && `Muut ComfyUI-mallit vievät ${formatSize(data.unknown_comfy_bytes)}.`,
    removed && `Viimeksi poistettu ${removed.automatic ? "automaattisesti " : ""}${removed.repo}.`,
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
    if (session === csrf) renderStorage(data);
  } catch (error) {
    if (session === csrf) {
      if (storageData) $("#automatic-eviction").checked = storageData.automatic;
      $("#storage-summary").textContent = error.message;
    }
  } finally { storagePending = false; renderControls(); }
}

function refreshStorage() { return loadStorage(); }
function changeStorage(action, body) { return loadStorage(action, body); }
$("#refresh-storage").addEventListener("click", refreshStorage);
$("#automatic-eviction").addEventListener("change", (event) => {
  changeStorage("policy", { enabled: event.currentTarget.checked });
});

$("#stop").addEventListener("click", async () => {
  if (actionPending || lastStatus?.busy) return;
  actionPending = true;
  renderControls();
  try { await api("/api/stop", { method: "POST" }); await refreshStatus(); }
  catch (error) { feedback(error.message); }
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
    $("#model-id-copy-status").textContent = "";
  }
  $("#copy-model-id").disabled = !modelId;
  const context = modelId ? lastStatus?.context_length : null;
  $("#model-context").hidden = !context;
  $("#model-context").textContent = context ? `Kontekstiraja ${context.toLocaleString("fi-FI")} tokenia` : "";
  const repo = activeModel || catalog[project][0]?.repo;
  let endpoint, payload;
  if (project === "vllm") {
    endpoint = base + "/chat/completions";
    payload = { model: repo, messages: [{ role: "user", content: "Hei! Kirjoita lyhyt tervehdys." }], max_tokens: 100 };
    $("#connection-help").textContent = "Valitse esimerkiksi Clinessa OpenAI-yhteensopiva palvelu ja täytä yllä olevat API-osoite, API-avain ja Model ID.";
  } else if (project === "omni") {
    endpoint = base + "/images/generations";
    payload = { model: repo, prompt: "A small wooden cabin in a Finnish forest", size: "1024x1024", n: 1, response_format: "b64_json" };
    $("#connection-help").textContent = "Kuvagenerointi käyttää images/generations-rajapintaa. Asiakasohjelman täytyy tukea tätä; pelkkä keskustelurajapinnan tuki ei riitä.";
  } else {
    endpoint = base + "system_stats";
    $("#connection-help").textContent = "Avaa ComfyUI yllä olevasta linkistä. Mallipaketti on ladattu, mutta valitse malli työnkulun lataussolmussa itse. API-työnkulut lähetetään /comfy/prompt-osoitteeseen.";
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
    $("#show-connections").textContent = $("#connections").hidden ? "Näytä yhteystiedot" : "Piilota yhteystiedot";
    updateConnection();
  } catch (error) { feedback(error.message); }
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
      status.textContent = "Model ID valittu. Kopioi Ctrl+C / Cmd+C.";
      return;
    }
  }
  if (csrf === session && field.value === value) status.textContent = "Model ID kopioitu.";
});
$("#copy-example").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText($("#example").textContent); }
  catch {
    const range = document.createRange();
    range.selectNodeContents($("#example"));
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    feedback("Esimerkki valittu. Kopioi Ctrl+C / Cmd+C.");
  }
});
$("#refresh-logs").addEventListener("click", async () => {
  try {
    const session = csrf;
    const result = await api("/api/logs/" + $("#log-project").value);
    if (csrf && csrf === session) $("#log-output").textContent = result.logs;
  }
  catch (error) { feedback(error.message); }
});

(async () => {
  try { csrf = (await api("/api/session")).csrf; await showStudio(); }
  catch { showLogin(); }
})();
setInterval(refreshStatus, 3000);
