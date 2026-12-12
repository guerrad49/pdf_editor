/** Application bootstrap, event listeners, and API request wiring. */

import { OPS, describeOp, parseSpecClient } from "./pages.js";
import {
  clearState,
  currentEntry,
  currentFile,
  ensurePdfExt,
  ensureWorkingInMerge,
  formatBytes,
  loadNewDocumentState,
  pushWorkingState,
  resetHistory,
  resolveMergeFile,
  state,
  stepRedo,
  stepUndo,
} from "./state.js";
import {
  $,
  clearFeedback,
  closeHistoryPopover,
  extractFilename,
  refreshPreview,
  renderDropzone,
  renderInfo,
  renderMergeList,
  renderPageChips,
  renderPagePicker,
  renderWorkspace,
  renderWorkspaceSub,
  showError,
  showSuccess,
  syncThemeButton,
  toggleHistoryPopover,
  toggleTheme,
  triggerDownload,
} from "./ui.js";

function loadNewDocument(file) {
  loadNewDocumentState(file);
  $("pagesInput").value = "";
  clearFeedback();
  renderWorkspace();
}

function downloadWorkingPdf() {
  const file = currentFile();
  if (!file) return;
  const targetName = ensurePdfExt($("workingName").value || file.name);
  const url = URL.createObjectURL(file);
  triggerDownload(url, targetName);
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function performUndo() {
  if (!stepUndo()) return;
  $("pagesInput").value = "";
  clearFeedback();
  renderWorkspace();
}

function performRedo() {
  if (!stepRedo()) return;
  $("pagesInput").value = "";
  clearFeedback();
  renderWorkspace();
}

function addFiles(fileList) {
  const incoming = Array.from(fileList || []);
  if (!incoming.length) return;
  clearFeedback();
  if (OPS[state.op].multiple) {
    ensureWorkingInMerge();
    incoming.forEach((f) => {
      state.mergeItems.push({ kind: "extra", file: f });
    });
    renderMergeList();
  } else {
    loadNewDocument(incoming[0]);
  }
}

function selectOp(op) {
  state.op = op;
  state.selectedPages = [];
  const cfg = OPS[op];
  clearFeedback();

  document.querySelectorAll(".tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.op === op);
  });

  $("opDesc").textContent = cfg.desc;
  $("submitBtn").textContent = cfg.label;
  $("fileInput").multiple = cfg.multiple;

  if (op === "merge") {
    ensureWorkingInMerge();
  }

  if (cfg.pages) {
    $("pagesField").classList.remove("hidden");
    $("pagesLabel").textContent = cfg.pages.label;
    $("pagesInput").placeholder = cfg.pages.placeholder;
    $("pagesInput").value = "";
    $("pagesHint").textContent = cfg.pages.hint;
  } else {
    $("pagesField").classList.add("hidden");
  }

  $("angleField").classList.toggle("hidden", !cfg.angle);
  $("compressRow").classList.toggle("hidden", !cfg.compress);
  renderDropzone();
  renderMergeList();
  renderPagePicker();
}

$("themeToggle").addEventListener("click", toggleTheme);

$("workingBadge").addEventListener("click", (e) => {
  e.stopPropagation();
  toggleHistoryPopover();
});

document.addEventListener("click", (e) => {
  if (
    state.historyOpen &&
    !$("historyPopover").contains(e.target) &&
    e.target !== $("workingBadge")
  ) {
    closeHistoryPopover();
  }
});

$("pagesInput").addEventListener("input", () => {
  const entry = currentEntry();
  const total = entry ? entry.pageCount : null;
  if (!total) return;
  state.selectedPages = parseSpecClient($("pagesInput").value, total);
  renderPageChips(total);
});

$("workingName").addEventListener("input", () => {
  const val = $("workingName").value.trim();
  state.customFilename = val || null;
});

$("workingName").addEventListener("blur", () => {
  const entry = currentEntry();
  if (!entry) return;
  const normalized = ensurePdfExt(state.customFilename || entry.file.name);
  $("workingName").value = normalized;
  if (state.customFilename) {
    state.customFilename = normalized;
  }
});

$("undoBtn").addEventListener("click", performUndo);
$("redoBtn").addEventListener("click", performRedo);
$("resetBtn").addEventListener("click", () => {
  if (!resetHistory()) return;
  $("pagesInput").value = "";
  clearFeedback();
  renderWorkspace();
});
$("previewBtn").addEventListener("click", () => {
  state.previewOpen = !state.previewOpen;
  refreshPreview();
});
$("downloadBtn").addEventListener("click", downloadWorkingPdf);
$("clearBtn").addEventListener("click", () => {
  clearState();
  $("pagesInput").value = "";
  clearFeedback();
  renderWorkspace();
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && state.historyOpen) {
    closeHistoryPopover();
    return;
  }
  const tag = (e.target && e.target.tagName) || "";
  if (tag === "INPUT" || tag === "TEXTAREA") return;
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") {
    e.preventDefault();
    if (e.shiftKey) {
      performRedo();
    } else {
      performUndo();
    }
  }
});

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => selectOp(btn.dataset.op));
});

document.querySelectorAll(".angle-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    state.angle = Number(btn.dataset.angle);
    document.querySelectorAll(".angle-btn").forEach((b) => {
      b.classList.toggle("active", b === btn);
    });
  });
});

const dropzone = $("dropzone");
const fileInput = $("fileInput");
dropzone.addEventListener("click", () => fileInput.click());
dropzone.addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    fileInput.click();
  }
});
fileInput.addEventListener("change", () => {
  addFiles(fileInput.files);
  fileInput.value = "";
});
dropzone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropzone.classList.add("dragover");
});
dropzone.addEventListener("dragleave", () => {
  dropzone.classList.remove("dragover");
});
dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  addFiles(e.dataTransfer.files);
});

$("editorForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  clearFeedback();

  const cfg = OPS[state.op];
  const formData = new FormData();
  let mergeCount = 0;

  if (cfg.multiple) {
    const files = state.mergeItems.map(resolveMergeFile).filter(Boolean);
    if (files.length < 2) {
      showError("Add at least two PDF files to merge.");
      return;
    }
    mergeCount = files.length;
    files.forEach((f) => formData.append("files", f));
  } else {
    const active = currentFile();
    if (!active) {
      showError("Please choose a PDF file first.");
      return;
    }
    formData.append("file", active);
  }

  let pagesVal = "";
  if (cfg.pages) {
    pagesVal = $("pagesInput").value.trim();
    if (cfg.pages.required && !pagesVal) {
      showError("Please specify page numbers.");
      return;
    }
    if (pagesVal) formData.append("pages", pagesVal);
  }

  if (cfg.angle) {
    formData.append("angle", String(state.angle));
  }

  const password = $("passwordInput").value;
  if (password) formData.append("password", password);
  if (cfg.compress && $("compressInput").checked) {
    formData.append("compress", "true");
  }

  const btn = $("submitBtn");
  btn.disabled = true;
  btn.textContent = "Processing...";

  try {
    const resp = await fetch(`/api/${state.op}`, {
      method: "POST",
      body: formData,
    });

    const contentType = resp.headers.get("Content-Type") || "";
    if (!resp.ok) {
      if (contentType.includes("application/json")) {
        const err = await resp.json();
        showError(err.error || "Request failed.");
      } else {
        showError(`Request failed (HTTP ${resp.status}).`);
      }
      return;
    }

    if (state.op === "info") {
      const infoData = await resp.json();
      const entry = currentEntry();
      if (entry && entry.pageCount === null) {
        entry.pageCount = infoData.pages;
        renderWorkspaceSub();
      }
      renderInfo(infoData);
      return;
    }

    const blob = await resp.blob();
    if (state.op === "split") {
      const zipName = extractFilename(
        resp.headers.get("Content-Disposition"),
        "pages.zip"
      );
      state.splitZipUrl = URL.createObjectURL(blob);
      state.splitZipName = zipName;
      showSuccess(
        `Split archive ready: ${zipName} (${formatBytes(blob.size)})`,
        "Download ZIP",
        () => triggerDownload(state.splitZipUrl, state.splitZipName)
      );
      return;
    }

    const suggested = extractFilename(
      resp.headers.get("Content-Disposition"),
      "output.pdf"
    );
    const label = describeOp(state.op, pagesVal, mergeCount, state.angle);
    pushWorkingState(blob, suggested, label);
    $("pagesInput").value = "";
    renderWorkspace();
    showSuccess(
      `${label}. Continue editing or click Download PDF when ready.`
    );
  } catch (err) {
    showError(`Network error: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = cfg.label;
  }
});

syncThemeButton();
selectOp("reorder");
