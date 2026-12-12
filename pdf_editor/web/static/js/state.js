/** Client-side workbench state, history stack, and file helpers. */

export const state = {
  op: "reorder",
  history: [],
  historyIndex: -1,
  originalStem: "document",
  customFilename: null,
  mergeItems: [],
  selectedPages: [],
  angle: 90,
  previewOpen: false,
  previewUrl: null,
  historyOpen: false,
  splitZipUrl: null,
  splitZipName: null,
};

export function currentEntry() {
  return state.historyIndex >= 0
    ? state.history[state.historyIndex]
    : null;
}

export function currentFile() {
  const entry = currentEntry();
  return entry ? entry.file : null;
}

export function stemOf(filename) {
  return filename.replace(/\.pdf$/i, "") || "document";
}

export function ensurePdfExt(name) {
  const cleaned = name.trim() || "document.pdf";
  return /\.pdf$/i.test(cleaned) ? cleaned : `${cleaned}.pdf`;
}

export function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function clearSplitZip() {
  if (state.splitZipUrl) {
    URL.revokeObjectURL(state.splitZipUrl);
    state.splitZipUrl = null;
    state.splitZipName = null;
  }
}

export function ensureWorkingInMerge() {
  if (
    currentFile() &&
    !state.mergeItems.some((item) => item.kind === "working")
  ) {
    state.mergeItems.unshift({ kind: "working" });
  }
}

export function resolveMergeFile(item) {
  return item.kind === "working" ? currentFile() : item.file;
}

export function loadNewDocumentState(file) {
  state.history = [{ file, label: "Loaded original file", pageCount: null }];
  state.historyIndex = 0;
  state.originalStem = stemOf(file.name);
  state.customFilename = null;
  state.mergeItems = [{ kind: "working" }];
  state.selectedPages = [];
}

export function pushWorkingState(blob, suggestedName, label) {
  const nextStep = state.historyIndex + 1;
  const finalName =
    state.customFilename ||
    (nextStep <= 1 ? suggestedName : `${state.originalStem}_edited.pdf`);
  const nextFile = new File([blob], ensurePdfExt(finalName), {
    type: "application/pdf",
  });

  state.history = state.history.slice(0, state.historyIndex + 1);
  state.history.push({ file: nextFile, label, pageCount: null });
  state.historyIndex = state.history.length - 1;
  if (state.historyIndex === 0) {
    state.originalStem = stemOf(finalName);
  }
  state.mergeItems = [{ kind: "working" }];
  state.selectedPages = [];
}

export function stepUndo() {
  if (state.historyIndex <= 0) return false;
  state.historyIndex -= 1;
  state.selectedPages = [];
  return true;
}

export function stepRedo() {
  if (state.historyIndex >= state.history.length - 1) return false;
  state.historyIndex += 1;
  state.selectedPages = [];
  return true;
}

export function resetHistory() {
  if (state.historyIndex === 0) return false;
  state.historyIndex = 0;
  state.selectedPages = [];
  return true;
}

export function jumpToHistory(index) {
  if (index < 0 || index >= state.history.length) return false;
  state.historyIndex = index;
  state.selectedPages = [];
  return true;
}

export function clearState() {
  state.history = [];
  state.historyIndex = -1;
  state.customFilename = null;
  state.mergeItems = [];
  state.selectedPages = [];
  state.previewOpen = false;
}
