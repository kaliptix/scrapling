const form = document.getElementById("scrape-form");
const runBtn = document.getElementById("run-btn");
const copyBtn = document.getElementById("copy-btn");
const resultMeta = document.getElementById("result-meta");
const resultBody = document.getElementById("result-body");
const outputSelect = document.getElementById("output");
const fieldsPanel = document.getElementById("fields-panel");
const presetsEl = document.getElementById("presets");

let lastContent = "";

function setBusy(busy) {
  runBtn.disabled = busy;
  runBtn.classList.toggle("loading", busy);
}

function renderMeta(pills) {
  resultMeta.innerHTML = pills
    .map(([text, cls]) => `<span class="meta-pill ${cls || ""}">${escapeHtml(text)}</span>`)
    .join("");
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function formatContent(content) {
  if (typeof content === "string") return content;
  return JSON.stringify(content, null, 2);
}

function toggleFieldsPanel() {
  fieldsPanel.classList.toggle("hidden", outputSelect.value !== "json_fields");
}

outputSelect.addEventListener("change", toggleFieldsPanel);
toggleFieldsPanel();

async function loadPresets() {
  try {
    const res = await fetch("/api/presets");
    const presets = await res.json();
    presetsEl.innerHTML = "";
    for (const preset of presets) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "preset";
      btn.setAttribute("role", "listitem");
      btn.dataset.id = preset.id;
      btn.innerHTML = `<strong>${escapeHtml(preset.label)}</strong><span>${escapeHtml(preset.blurb)}</span>`;
      btn.addEventListener("click", () => applyPreset(preset, btn));
      presetsEl.appendChild(btn);
    }
    const first = presetsEl.querySelector(".preset");
    if (first) first.classList.add("active");
  } catch {
    presetsEl.innerHTML = "";
  }
}

function applyPreset(preset, btn) {
  document.querySelectorAll(".preset").forEach((el) => el.classList.remove("active"));
  btn.classList.add("active");
  form.url.value = preset.url;
  form.mode.value = preset.mode;
  form.output.value = preset.output;
  form.css_selector.value = preset.css_selector || "";
  toggleFieldsPanel();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  setBusy(true);
  copyBtn.disabled = true;
  renderMeta([["Fetching…", "busy"]]);
  resultBody.querySelector("code").textContent = "Working…";

  const payload = {
    url: form.url.value.trim(),
    mode: form.mode.value,
    css_selector: form.css_selector.value.trim() || null,
    output: form.output.value,
    ai_targeted: form.ai_targeted.checked,
  };

  if (payload.output === "json_fields") {
    try {
      payload.fields = JSON.parse(form.fields.value);
    } catch {
      setBusy(false);
      renderMeta([["Invalid field map JSON", "err"]]);
      resultBody.querySelector("code").textContent = "Fix the field map JSON and try again.";
      return;
    }
  }

  try {
    const res = await fetch("/api/scrape", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Request failed");
    }

    lastContent = formatContent(data.content);
    resultBody.querySelector("code").textContent = lastContent || "(empty result)";
    copyBtn.disabled = !lastContent;

    const pills = [
      [`HTTP ${data.status}`, "ok"],
      [data.mode, ""],
      [data.output, ""],
    ];
    if (data.css_selector) pills.push([data.css_selector, ""]);
    if (data.meta?.chars != null) pills.push([`${data.meta.chars} chars`, ""]);
    if (data.meta?.items != null) pills.push([`${data.meta.items} items`, ""]);
    renderMeta(pills);
  } catch (err) {
    lastContent = "";
    copyBtn.disabled = true;
    const message = err?.message || String(err);
    renderMeta([["Error", "err"]]);
    resultBody.querySelector("code").textContent = message;
  } finally {
    setBusy(false);
  }
});

copyBtn.addEventListener("click", async () => {
  if (!lastContent) return;
  try {
    await navigator.clipboard.writeText(lastContent);
    copyBtn.textContent = "Copied";
    setTimeout(() => {
      copyBtn.textContent = "Copy result";
    }, 1200);
  } catch {
    copyBtn.textContent = "Copy failed";
    setTimeout(() => {
      copyBtn.textContent = "Copy result";
    }, 1200);
  }
});

loadPresets();
