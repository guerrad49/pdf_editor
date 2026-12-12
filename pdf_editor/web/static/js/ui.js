/** DOM rendering, theme toggle, preview, and feedback helpers. */

import { OPS, formatRanges, parseSpecClient } from "./pages.js";
import {
  clearSplitZip,
  currentEntry,
  currentFile,
  formatBytes,
  jumpToHistory,
  resolveMergeFile,
  state,
} from "./state.js";

export const $ = (id) => document.getElementById(id);

const SUN_SVG =
  '<circle cx="12" cy="12" r="4"></circle>' +
  '<path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41' +
  'M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"></path>';
const MOON_SVG =
  '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>';

export function syncThemeButton() {
  const dark = document.documentElement.dataset.theme === "dark";
  $("themeIcon").innerHTML = dark ? SUN_SVG : MOON_SVG;
  $("themeLabel").textContent = dark ? "Light" : "Dark";
  $("themeToggle").setAttribute("aria-pressed", String(dark));
}

export function toggleTheme() {
  const next =
    document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = next;
  localStorage.setItem("pdf-editor-theme", next);
  syncThemeButton();
}

export function clearFeedback() {
  $("errorBanner").classList.add("hidden");
  $("successBanner").classList.add("hidden");
  $("infoPanel").classList.add("hidden");
  clearSplitZip();
}

export function showError(message) {
  const el = $("errorBanner");
  el.textContent = message;
  el.classList.remove("hidden");
}

export function showSuccess(message, buttonText, onClick) {
  const banner = $("successBanner");
  banner.innerHTML = "";
  const span = document.createElement("span");
  span.textContent = message;
  banner.appendChild(span);

  if (buttonText && onClick) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn-download";
    btn.textContent = buttonText;
    btn.addEventListener("click", onClick);
    banner.appendChild(btn);
  }
  banner.classList.remove("hidden");
}

export function closeHistoryPopover() {
  state.historyOpen = false;
  $("historyPopover").classList.add("hidden");
  $("workingBadge").setAttribute("aria-expanded", "false");
}

export function renderHistoryPopover() {
  const pop = $("historyPopover");
  pop.innerHTML = "";

  state.history.forEach((entry, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "history-item";
    if (idx === state.historyIndex) btn.classList.add("active");
    if (idx > state.historyIndex) btn.classList.add("future");

    const title = document.createElement("span");
    title.textContent = idx === 0 ? "0. Original" : `${idx}. ${entry.label}`;

    const meta = document.createElement("span");
    meta.className = "history-item-meta";
    meta.textContent = entry.pageCount !== null ? `${entry.pageCount}p` : "";

    btn.append(title, meta);
    btn.addEventListener("click", () => {
      jumpToHistory(idx);
      $("pagesInput").value = "";
      closeHistoryPopover();
      clearFeedback();
      renderWorkspace();
    });
    pop.appendChild(btn);
  });
}

export function toggleHistoryPopover() {
  if (state.history.length === 0) return;
  state.historyOpen = !state.historyOpen;
  if (state.historyOpen) {
    renderHistoryPopover();
    $("historyPopover").classList.remove("hidden");
    $("workingBadge").setAttribute("aria-expanded", "true");
  } else {
    closeHistoryPopover();
  }
}

export async function fetchPageCountFor(entry) {
  if (!entry || entry.pageCount !== null || entry.fetchingInfo) return;
  entry.fetchingInfo = true;
  try {
    const fd = new FormData();
    fd.append("file", entry.file);
    const pw = $("passwordInput").value;
    if (pw) fd.append("password", pw);
    const resp = await fetch("/api/info", { method: "POST", body: fd });
    if (resp.ok) {
      const data = await resp.json();
      entry.pageCount = data.pages;
    }
  } catch (_err) {
    // Ignore silent auto-inspect failures (e.g. password needed).
  } finally {
    entry.fetchingInfo = false;
    if (currentEntry() === entry) {
      renderWorkspaceSub();
      renderPagePicker();
    }
  }
}

export function renderWorkspaceSub() {
  const entry = currentEntry();
  if (!entry) return;
  const parts = [];
  if (entry.pageCount !== null) {
    parts.push(`${entry.pageCount} page${entry.pageCount === 1 ? "" : "s"}`);
  }
  parts.push(formatBytes(entry.file.size));
  parts.push(entry.label);
  $("workingSub").textContent = parts.join(" \u00b7 ");
}

export function renderPageChips(total) {
  const container = $("pageChips");
  container.innerHTML = "";
  const selectedSet = new Set(state.selectedPages);
  const cfg = OPS[state.op];

  for (let page = 1; page <= total; page += 1) {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "page-chip";
    if (selectedSet.has(page)) chip.classList.add("selected");
    chip.textContent = String(page);
    chip.addEventListener("click", () => {
      const idx = state.selectedPages.indexOf(page);
      if (idx >= 0) {
        state.selectedPages.splice(idx, 1);
      } else {
        state.selectedPages.push(page);
      }
      $("pagesInput").value = cfg.orderedChips
        ? state.selectedPages.join(", ")
        : formatRanges(state.selectedPages);
      renderPageChips(total);
    });
    container.appendChild(chip);
  }
}

export function renderPagePicker() {
  const picker = $("pagePicker");
  const cfg = OPS[state.op];
  const entry = currentEntry();
  const total = entry ? entry.pageCount : null;

  if (!cfg.pages || !total || total <= 0) {
    picker.classList.add("hidden");
    return;
  }

  picker.classList.remove("hidden");
  $("pickerLabel").textContent = cfg.orderedChips
    ? `Click pages in order (1-${total})`
    : `Click pages to toggle (1-${total})`;

  const pills = $("quickPills");
  pills.innerHTML = "";

  const shortcuts = [];
  if (state.op !== "reorder") {
    shortcuts.push(["Odd", "odd"]);
    if (total >= 2) shortcuts.push(["Even", "even"]);
  }
  if (cfg.allowReverse) {
    shortcuts.push(["Reverse", "reverse"]);
  }
  shortcuts.push(["Clear", ""]);

  shortcuts.forEach(([label, spec]) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "pill-btn";
    btn.textContent = label;
    btn.addEventListener("click", () => {
      $("pagesInput").value = spec;
      state.selectedPages = parseSpecClient(spec, total);
      renderPageChips(total);
    });
    pills.appendChild(btn);
  });

  renderPageChips(total);
}

export function refreshPreview() {
  const frame = $("workingPreview");
  if (state.previewUrl) {
    URL.revokeObjectURL(state.previewUrl);
    state.previewUrl = null;
  }
  const file = currentFile();
  if (state.previewOpen && file) {
    state.previewUrl = URL.createObjectURL(file);
    frame.src = state.previewUrl;
    frame.classList.remove("hidden");
    $("previewBtn").textContent = "Hide";
  } else {
    frame.src = "";
    frame.classList.add("hidden");
    $("previewBtn").textContent = "Preview";
  }
}

export function renderDropzone() {
  const cfg = OPS[state.op];
  const dz = $("dropzone");
  const hasDoc = Boolean(currentFile());

  if (!cfg.multiple && hasDoc) {
    dz.classList.add("compact");
    $("dropTitle").textContent = "Replace working PDF";
    $("dropHint").textContent = "Drop a new file or click to switch";
  } else {
    dz.classList.remove("compact");
    $("dropTitle").textContent = cfg.multiple
      ? "Drop PDFs here or click to add files to merge"
      : "Drop a PDF here or click to browse";
    $("dropHint").textContent =
      "Edits stay in temporary browser state until you click Download";
  }
}

export function renderMergeList() {
  const list = $("mergeList");
  list.innerHTML = "";

  if (state.op !== "merge") {
    list.classList.add("hidden");
    return;
  }

  const activeItems = state.mergeItems.filter(
    (item) => resolveMergeFile(item) !== null
  );
  if (activeItems.length === 0) {
    list.classList.add("hidden");
    return;
  }

  list.classList.remove("hidden");
  activeItems.forEach((item, idx) => {
    const file = resolveMergeFile(item);
    const row = document.createElement("div");
    row.className = "file-item";

    const meta = document.createElement("div");
    meta.className = "file-meta";
    const name = document.createElement("span");
    name.className = "file-name";
    name.textContent = `${idx + 1}. ${file.name}`;
    meta.appendChild(name);

    if (item.kind === "working") {
      const tag = document.createElement("span");
      tag.className = "badge";
      tag.textContent = "Working PDF";
      meta.appendChild(tag);
    }

    const size = document.createElement("span");
    size.className = "file-size";
    size.textContent = formatBytes(file.size);
    meta.appendChild(size);

    const actions = document.createElement("div");
    actions.className = "file-actions";

    const up = document.createElement("button");
    up.type = "button";
    up.className = "icon-btn";
    up.textContent = "\u2191";
    up.disabled = idx === 0;
    up.addEventListener("click", () => {
      [state.mergeItems[idx - 1], state.mergeItems[idx]] = [
        state.mergeItems[idx],
        state.mergeItems[idx - 1],
      ];
      renderMergeList();
    });

    const down = document.createElement("button");
    down.type = "button";
    down.className = "icon-btn";
    down.textContent = "\u2193";
    down.disabled = idx === activeItems.length - 1;
    down.addEventListener("click", () => {
      [state.mergeItems[idx + 1], state.mergeItems[idx]] = [
        state.mergeItems[idx],
        state.mergeItems[idx + 1],
      ];
      renderMergeList();
    });

    const rm = document.createElement("button");
    rm.type = "button";
    rm.className = "icon-btn";
    rm.textContent = "\u00d7";
    rm.title = "Remove from merge list";
    rm.addEventListener("click", () => {
      state.mergeItems.splice(idx, 1);
      renderMergeList();
    });

    actions.append(up, down, rm);
    row.append(meta, actions);
    list.appendChild(row);
  });
}

export function renderWorkspace() {
  const entry = currentEntry();
  const bar = $("workingBar");

  if (!entry) {
    bar.classList.add("hidden");
    closeHistoryPopover();
    state.previewOpen = false;
    refreshPreview();
    renderDropzone();
    renderMergeList();
    renderPagePicker();
    return;
  }

  bar.classList.remove("hidden");
  $("workingName").value = state.customFilename || entry.file.name;
  const badgeLabel =
    state.historyIndex === 0
      ? "Original"
      : `${state.historyIndex} edit${state.historyIndex === 1 ? "" : "s"}`;
  $("workingBadge").textContent = `${badgeLabel} \u25be`;
  renderWorkspaceSub();

  $("undoBtn").disabled = state.historyIndex <= 0;
  $("redoBtn").disabled = state.historyIndex >= state.history.length - 1;
  $("resetBtn").disabled = state.historyIndex === 0;

  if (state.historyOpen) renderHistoryPopover();
  refreshPreview();
  renderDropzone();
  renderMergeList();
  renderPagePicker();
  fetchPageCountFor(entry);
}

export function renderInfo(data) {
  const panel = $("infoPanel");
  panel.innerHTML = "";

  const grid = document.createElement("div");
  grid.className = "info-grid";
  const stats = [
    ["File", data.filename],
    ["Pages", String(data.pages)],
    ["Encrypted", data.encrypted ? "Yes" : "No"],
  ];
  stats.forEach(([label, value]) => {
    const box = document.createElement("div");
    box.className = "stat";
    const l = document.createElement("div");
    l.className = "stat-label";
    l.textContent = label;
    const v = document.createElement("div");
    v.className = "stat-value";
    v.textContent = value;
    v.title = value;
    box.append(l, v);
    grid.appendChild(box);
  });
  panel.appendChild(grid);

  const entries = Object.entries(data.metadata || {});
  if (entries.length) {
    const table = document.createElement("table");
    table.className = "meta-table";
    entries.forEach(([k, v]) => {
      const tr = document.createElement("tr");
      const th = document.createElement("th");
      th.textContent = k;
      const td = document.createElement("td");
      td.textContent = v;
      tr.append(th, td);
      table.appendChild(tr);
    });
    panel.appendChild(table);
  }
  panel.classList.remove("hidden");
}

export function extractFilename(disposition, fallback) {
  const match = /filename="?([^";]+)"?/i.exec(disposition || "");
  return match ? match[1] : fallback;
}

export function triggerDownload(url, filename) {
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
}
