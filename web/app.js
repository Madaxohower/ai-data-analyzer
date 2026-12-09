const state = {
  model: "",
  knowledgeHistory: [],
  dataHistory: [],
  dataset: null,
  documents: [],
};

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const svgNamespace = "http://www.w3.org/2000/svg";

async function api(path, options = {}) {
  const response = await fetch(path, options);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `Request failed (${response.status}).`);
  }
  return payload;
}

function showToast(message, kind = "", duration = 4200) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.className = `toast visible ${kind}`.trim();
  window.clearTimeout(showToast.timeout);
  showToast.timeout = window.setTimeout(() => {
    toast.className = "toast";
  }, duration);
}

function setPage(name) {
  const pageNames = {
    overview: "Overview",
    knowledge: "Knowledge base",
    data: "Data workspace",
    settings: "Settings",
  };
  const nextPage = pageNames[name] ? name : "overview";
  $$(".page").forEach((page) => page.classList.toggle("active", page.id === `page-${nextPage}`));
  $$(".nav-item").forEach((item) => item.classList.toggle("active", item.dataset.page === nextPage));
  $("#breadcrumb-current").textContent = pageNames[nextPage];
  $("#sidebar").classList.remove("open");
  history.replaceState(null, "", `#${nextPage}`);
  if (nextPage === "knowledge") loadDocuments();
  if (nextPage === "data") loadCurrentDataset();
}

function setStatus(text, kind = "") {
  const status = $("#connection-status");
  status.className = `connection-status ${kind}`.trim();
  $("span", status).textContent = text;
  $("#settings-ai-status").innerHTML = `<i></i>${text}`;
}

function formatNumber(value) {
  return new Intl.NumberFormat().format(value || 0);
}

function modelLabel(model) {
  if (model.includes("120b")) return "GPT-OSS 120B";
  if (model.includes("20b")) return "GPT-OSS 20B";
  if (model.includes("qwen")) return "Qwen 3.6 27B";
  return model;
}

function fillModelSelect(models) {
  const select = $("#model-select");
  select.replaceChildren();
  models.forEach((model) => {
    const option = document.createElement("option");
    option.value = model;
    option.textContent = modelLabel(model);
    select.append(option);
  });
  state.model = models[0] || "";
  select.value = state.model;
  select.addEventListener("change", () => {
    state.model = select.value;
  });
}

function documentIcon(filename) {
  const extension = filename.split(".").pop().toLowerCase();
  const icon = document.createElement("span");
  icon.className = `document-file-icon ${extension}`;
  icon.textContent = extension.toUpperCase().slice(0, 4);
  return icon;
}

function createDocumentRow(filename) {
  const row = document.createElement("div");
  row.className = "document-row";
  row.append(documentIcon(filename));

  const copy = document.createElement("span");
  copy.className = "document-row-copy";
  const name = document.createElement("strong");
  name.textContent = filename;
  const label = document.createElement("small");
  label.textContent = "Indexed and ready to search";
  copy.append(name, label);

  const check = document.createElement("span");
  check.className = "document-check";
  check.textContent = "✓";
  row.append(copy, check);
  return row;
}

function renderDocumentLists(documents) {
  state.documents = documents;
  $("#nav-document-count").textContent = formatNumber(documents.length);
  $("#document-count-pill").textContent = formatNumber(documents.length);

  const list = $("#document-list");
  const recent = $("#overview-documents");
  list.replaceChildren();
  recent.replaceChildren();
  if (!documents.length) {
    const empty = document.createElement("div");
    empty.className = "empty-inline";
    empty.textContent = "No indexed files yet.";
    list.append(empty);

    const overviewEmpty = document.createElement("div");
    overviewEmpty.className = "empty-inline";
    const icon = document.createElement("span");
    icon.className = "empty-icon";
    icon.textContent = "▤";
    const text = document.createElement("span");
    text.textContent = "No documents indexed yet. Add your first company document to get started.";
    overviewEmpty.append(icon, text);
    recent.append(overviewEmpty);
    $("#overview-doc-count").textContent = "0";
    return;
  }

  documents.forEach((filename) => list.append(createDocumentRow(filename)));
  documents.slice(0, 4).forEach((filename) => recent.append(createDocumentRow(filename)));
  $("#overview-doc-count").textContent = formatNumber(documents.length);
}

async function loadDocuments() {
  try {
    const result = await api("/api/documents");
    renderDocumentLists(result.documents || []);
  } catch (error) {
    showToast(error.message, "error");
  }
}

function appendMessage(container, role, content, sources = []) {
  const bubble = document.createElement("div");
  bubble.className = `chat-bubble ${role}`;
  bubble.textContent = content;
  if (sources.length) {
    const citations = document.createElement("div");
    citations.className = "citation-list";
    sources.forEach((source) => {
      const citation = document.createElement("div");
      citation.className = "citation-item";
      citation.textContent = `${source.source} · page ${source.page}`;
      citations.append(citation);
    });
    bubble.append(citations);
  }
  container.append(bubble);
  container.scrollTop = container.scrollHeight;
  return bubble;
}

function setComposerBusy(form, busy) {
  const submit = $(".send-button", form);
  submit.disabled = busy;
  submit.textContent = busy ? "…" : "↑";
  submit.setAttribute("aria-label", busy ? "Sending" : "Send question");
}

async function askKnowledge(question) {
  const input = $("#knowledge-question");
  const form = $("#knowledge-form");
  const messages = $("#knowledge-messages");
  const prompt = question || input.value.trim();
  if (!prompt) return;

  $("#knowledge-intro").classList.add("hidden");
  const priorHistory = state.knowledgeHistory.slice(-12);
  appendMessage(messages, "user", prompt);
  input.value = "";
  const pending = appendMessage(messages, "assistant", "Thinking…");
  pending.classList.add("typing-indicator");
  setComposerBusy(form, true);

  try {
    const result = await api("/api/knowledge/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: prompt,
        model: state.model,
        top_k: 4,
        history: priorHistory,
      }),
    });
    pending.classList.remove("typing-indicator");
    pending.textContent = result.answer;
    if (result.sources?.length) {
      const citations = document.createElement("div");
      citations.className = "citation-list";
      result.sources.forEach((source) => {
        const citation = document.createElement("div");
        citation.className = "citation-item";
        citation.textContent = `${source.source} · page ${source.page}`;
        citations.append(citation);
      });
      pending.append(citations);
    }
    state.knowledgeHistory.push(
      { role: "user", content: prompt },
      { role: "assistant", content: result.answer },
    );
    state.knowledgeHistory = state.knowledgeHistory.slice(-20);
  } catch (error) {
    pending.classList.remove("typing-indicator");
    pending.textContent = error.message;
    pending.classList.add("error-message");
    showToast(error.message, "error");
  } finally {
    setComposerBusy(form, false);
    input.focus();
  }
}

function selectedDocumentFiles() {
  return [...$("#document-input").files];
}

$("#document-input").addEventListener("change", () => {
  const files = selectedDocumentFiles();
  $("#selected-documents").textContent = files.length
    ? files.map((file) => file.name).join(", ")
    : "No files selected";
  $("#index-documents").disabled = files.length === 0;
});

const dropzone = $("#document-dropzone");
["dragenter", "dragover"].forEach((eventName) => {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.add("drag-over");
  });
});
["dragleave", "drop"].forEach((eventName) => {
  dropzone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropzone.classList.remove("drag-over");
  });
});
dropzone.addEventListener("drop", (event) => {
  const files = [...event.dataTransfer.files];
  if (!files.length) return;
  const input = $("#document-input");
  const transfer = new DataTransfer();
  files.forEach((file) => transfer.items.add(file));
  input.files = transfer.files;
  input.dispatchEvent(new Event("change", { bubbles: true }));
});

$("#index-documents").addEventListener("click", async (event) => {
  const files = selectedDocumentFiles();
  if (!files.length) return;
  const button = event.currentTarget;
  button.disabled = true;
  $("span", button).textContent = "Indexing…";
  const formData = new FormData();
  files.forEach((file) => formData.append("files", file));
  try {
    const result = await api("/api/documents/index", { method: "POST", body: formData });
    renderDocumentLists(result.documents || []);
    $("#document-input").value = "";
    $("#selected-documents").textContent = "No files selected";
    showToast("Documents indexed and ready to search.", "success");
  } catch (error) {
    showToast(error.message, "error");
  } finally {
    button.disabled = selectedDocumentFiles().length === 0;
    $("span", button).textContent = "Index documents";
  }
});

$("#refresh-documents").addEventListener("click", loadDocuments);
$("#knowledge-form").addEventListener("submit", (event) => {
  event.preventDefault();
  askKnowledge();
});
$("#knowledge-question").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    $("#knowledge-form").requestSubmit();
  }
});
$$("[data-question]").forEach((button) => {
  button.addEventListener("click", () => askKnowledge(button.dataset.question));
});

function formatBytes(bytes) {
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function renderProfile(columns) {
  const body = $("#profile-table");
  body.replaceChildren();
  columns.forEach((column) => {
    const row = document.createElement("tr");
    [
      column.name,
      column.type,
      `${formatNumber(column.null_count)} (${column.null_pct}%)`,
      formatNumber(column.unique_count),
      (column.samples || []).join(", "),
    ].forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    body.append(row);
  });
}

function renderPreview(rows) {
  const head = $("#preview-head");
  const body = $("#preview-body");
  head.replaceChildren();
  body.replaceChildren();
  if (!rows.length) return;

  const columns = Object.keys(rows[0]);
  const headerRow = document.createElement("tr");
  columns.forEach((column) => {
    const cell = document.createElement("th");
    cell.textContent = column;
    headerRow.append(cell);
  });
  head.append(headerRow);
  rows.forEach((record) => {
    const row = document.createElement("tr");
    columns.forEach((column) => {
      const cell = document.createElement("td");
      cell.textContent = record[column] ?? "";
      row.append(cell);
    });
    body.append(row);
  });
}

function createSvg(tag, attributes = {}) {
  const element = document.createElementNS(svgNamespace, tag);
  Object.entries(attributes).forEach(([name, value]) => element.setAttribute(name, value));
  return element;
}

function lineChart(values) {
  const width = 300;
  const height = 100;
  const pad = 7;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const points = values.map((value, index) => {
    const x = pad + (index * (width - 2 * pad)) / Math.max(1, values.length - 1);
    const y = height - pad - ((value - min) / span) * (height - 2 * pad);
    return `${x},${y}`;
  }).join(" ");
  const svg = createSvg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": "Data trend" });
  [25, 50, 75].forEach((y) => svg.append(createSvg("line", { x1: 0, x2: width, y1: y, y2: y, stroke: "#eef0f5", "stroke-width": 1 })));
  svg.append(createSvg("polyline", { points, fill: "none", stroke: "#7669df", "stroke-width": 2.5, "stroke-linecap": "round", "stroke-linejoin": "round" }));
  return svg;
}

function renderBars(items) {
  const list = document.createElement("div");
  list.className = "bar-list";
  const max = Math.max(1, ...items.map((item) => item.value));
  items.forEach((item) => {
    const row = document.createElement("div");
    row.className = "bar-row";
    const label = document.createElement("span");
    label.className = "bar-label";
    label.textContent = item.label;
    const track = document.createElement("span");
    track.className = "bar-track";
    const fill = document.createElement("span");
    fill.className = "bar-fill";
    fill.style.width = `${Math.max(2, (item.value / max) * 100)}%`;
    track.append(fill);
    const value = document.createElement("span");
    value.className = "bar-value";
    value.textContent = formatNumber(item.value);
    row.append(label, track, value);
    list.append(row);
  });
  return list;
}

function renderCharts(charts) {
  const grid = $("#chart-grid");
  grid.replaceChildren();
  let chartCount = 0;

  (charts.numeric || []).forEach((series) => {
    if (!series.values.length) return;
    const card = document.createElement("article");
    card.className = "chart-card";
    const title = document.createElement("h3");
    title.textContent = `${series.name} · trend`;
    card.append(title, lineChart(series.values));
    grid.append(card);
    chartCount += 1;
  });
  (charts.categories || []).forEach((series) => {
    if (!series.items.length) return;
    const card = document.createElement("article");
    card.className = "chart-card";
    const title = document.createElement("h3");
    title.textContent = `${series.name} · distribution`;
    card.append(title, renderBars(series.items));
    grid.append(card);
    chartCount += 1;
  });
  if (charts.missing?.length) {
    const card = document.createElement("article");
    card.className = "chart-card";
    const title = document.createElement("h3");
    title.textContent = "Missing values by column";
    card.append(title, renderBars(charts.missing));
    grid.append(card);
    chartCount += 1;
  }
  if (!chartCount) {
    const empty = document.createElement("div");
    empty.className = "chart-empty";
    empty.textContent = "No chartable patterns or missing values found.";
    grid.append(empty);
  }
}

function renderDataset(snapshot, fileSize = null) {
  state.dataset = snapshot;
  $("#dataset-empty").classList.add("hidden");
  $("#dataset-dashboard").classList.remove("hidden");
  $("#dataset-filename").textContent = snapshot.filename;
  $("#dataset-meta").textContent = `${formatNumber(snapshot.rows)} rows · ${formatNumber(snapshot.columns_count)} columns${fileSize ? ` · ${formatBytes(fileSize)}` : ""}`;
  $("#data-row-count").textContent = formatNumber(snapshot.rows);
  $("#data-column-count").textContent = formatNumber(snapshot.columns_count);
  $("#data-missing-count").textContent = formatNumber(snapshot.missing);
  $("#data-duplicate-count").textContent = formatNumber(snapshot.duplicates);
  $("#overview-dataset-name").textContent = snapshot.filename;
  $("#overview-dataset-foot").textContent = `${formatNumber(snapshot.columns_count)} columns ready to analyze`;
  $("#overview-row-count").textContent = formatNumber(snapshot.rows);
  renderCharts(snapshot.charts || {});
  renderProfile(snapshot.columns || []);
  renderPreview(snapshot.preview || []);
}

async function loadCurrentDataset() {
  try {
    const result = await api("/api/data");
    if (result.loaded) renderDataset(result);
  } catch (error) {
    showToast(error.message, "error");
  }
}

async function uploadDataset(file) {
  const formData = new FormData();
  formData.append("file", file);
  showToast("Reading and profiling your dataset…", "", 10000);
  try {
    const result = await api("/api/data/upload", { method: "POST", body: formData });
    renderDataset(result, file.size);
    showToast(`${file.name} is ready to explore.`, "success");
  } catch (error) {
    showToast(error.message, "error");
  }
}

$("#dataset-input").addEventListener("change", (event) => {
  const [file] = event.target.files;
  if (file) uploadDataset(file);
  event.target.value = "";
});
$("#replace-dataset").addEventListener("click", () => $("#dataset-input").click());

async function askData(question) {
  const form = $("#data-form");
  const input = $("#data-question");
  const messages = $("#data-messages");
  const prompt = question || input.value.trim();
  if (!prompt) return;
  if (!state.dataset) {
    showToast("Upload a dataset before asking a question.", "error");
    return;
  }

  $("#data-chat-intro").classList.add("hidden");
  const priorHistory = state.dataHistory.slice(-12);
  appendMessage(messages, "user", prompt);
  input.value = "";
  const pending = appendMessage(messages, "assistant", "Analyzing your data…");
  pending.classList.add("typing-indicator");
  setComposerBusy(form, true);

  try {
    const result = await api("/api/data/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: prompt,
        model: state.model,
        mode: $("#analysis-mode").value,
        history: priorHistory,
      }),
    });
    pending.classList.remove("typing-indicator");
    pending.textContent = result.answer;
    state.dataHistory.push(
      { role: "user", content: prompt },
      { role: "assistant", content: result.answer },
    );
    state.dataHistory = state.dataHistory.slice(-20);
  } catch (error) {
    pending.classList.remove("typing-indicator");
    pending.textContent = error.message;
    pending.classList.add("error-message");
    showToast(error.message, "error");
  } finally {
    setComposerBusy(form, false);
    input.focus();
  }
}

$("#data-form").addEventListener("submit", (event) => {
  event.preventDefault();
  askData();
});
$("#data-question").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    $("#data-form").requestSubmit();
  }
});
$$("[data-data-question]").forEach((button) => {
  button.addEventListener("click", () => askData(button.dataset.dataQuestion));
});

$$("[data-page]").forEach((button) => {
  button.addEventListener("click", () => setPage(button.dataset.page));
});
$$("[data-go-page]").forEach((button) => {
  button.addEventListener("click", () => setPage(button.dataset.goPage));
});
$("#mobile-menu").addEventListener("click", () => $("#sidebar").classList.toggle("open"));
document.addEventListener("click", (event) => {
  if (window.innerWidth <= 900 && !event.target.closest(".sidebar") && !event.target.closest("#mobile-menu")) {
    $("#sidebar").classList.remove("open");
  }
});

async function initialize() {
  $("#current-date").textContent = new Intl.DateTimeFormat(undefined, {
    weekday: "long",
    month: "short",
    day: "numeric",
  }).format(new Date());
  try {
    const health = await api("/api/health");
    fillModelSelect(health.models || []);
    setStatus(
      health.ai_key_configured ? "AI ready" : "API key needed",
      health.ai_key_configured ? "" : "warning",
    );
    if (health.ai_key_configured) {
      $("#settings-ai-status").innerHTML = "<i></i> Connected";
    } else {
      $("#settings-ai-status").innerHTML = "<i></i> Add GROQ_API_KEY";
      $("#settings-ai-status").classList.add("warning");
    }
    const [documents, dataset] = await Promise.all([
      api("/api/documents"),
      api("/api/data"),
    ]);
    renderDocumentLists(documents.documents || []);
    if (dataset.loaded) renderDataset(dataset);
  } catch (error) {
    setStatus("Server unavailable", "error");
    showToast(error.message, "error", 9000);
  }

  const requestedPage = location.hash.slice(1);
  if (["overview", "knowledge", "data", "settings"].includes(requestedPage)) {
    setPage(requestedPage);
  }
}

initialize();
