/** Operation definitions and client-side page-spec helpers. */

export const OPS = {
  reorder: {
    label: "Apply Reorder",
    desc: "Permute a subset of pages in-place among their existing slots.",
    multiple: false,
    orderedChips: true,
    allowReverse: true,
    pages: {
      label: "Page order (comma-separated or keywords)",
      placeholder: "6, 2, 4  or  reverse  or  last, 1",
      hint: "Click chips in target order, or type 'reverse' / 'last, 1'.",
      required: true,
    },
    angle: false,
    compress: true,
  },
  remove: {
    label: "Apply Remove",
    desc: "Delete specific 1-indexed pages, ranges, or odd/even pages.",
    multiple: false,
    orderedChips: false,
    allowReverse: false,
    pages: {
      label: "Pages to remove",
      placeholder: "2, 4-6, 8-  or  even",
      hint: "Supports ranges (4-6), open-ended (8-), last, odd, even.",
      required: true,
    },
    angle: false,
    compress: true,
  },
  extract: {
    label: "Apply Extract",
    desc: "Keep only the selected pages, ranges, or keywords in order.",
    multiple: false,
    orderedChips: true,
    allowReverse: true,
    pages: {
      label: "Pages to keep",
      placeholder: "1-3, 7-  or  odd  or  reverse",
      hint: "Replaces the working document with only these pages.",
      required: true,
    },
    angle: false,
    compress: true,
  },
  rotate: {
    label: "Apply Rotation",
    desc: "Rotate all pages or a chosen subset clockwise.",
    multiple: false,
    orderedChips: false,
    allowReverse: false,
    pages: {
      label: "Pages to rotate (optional)",
      placeholder: "Leave blank for all pages (e.g. 1, 3-5, even)",
      hint: "Leave empty to rotate every page in the working PDF.",
      required: false,
    },
    angle: true,
    compress: true,
  },
  merge: {
    label: "Apply Merge",
    desc: "Combine two or more PDFs in order into the working document.",
    multiple: true,
    pages: null,
    angle: false,
    compress: true,
  },
  split: {
    label: "Prepare Split ZIP",
    desc: "Split every page of the working PDF into a downloadable ZIP.",
    multiple: false,
    pages: null,
    angle: false,
    compress: true,
  },
  info: {
    label: "Inspect PDF",
    desc: "View page count, encryption status, and embedded metadata.",
    multiple: false,
    pages: null,
    angle: false,
    compress: false,
  },
};

export function formatRanges(pages) {
  const sorted = [...new Set(pages)].sort((a, b) => a - b);
  const parts = [];
  let i = 0;
  while (i < sorted.length) {
    const start = sorted[i];
    let end = start;
    while (i + 1 < sorted.length && sorted[i + 1] === end + 1) {
      i += 1;
      end = sorted[i];
    }
    parts.push(start === end ? String(start) : `${start}-${end}`);
    i += 1;
  }
  return parts.join(", ");
}

export function parseSpecClient(spec, total) {
  const out = [];
  const cleaned = spec.trim();
  if (!cleaned || !total) return out;

  for (const raw of cleaned.split(",")) {
    const tok = raw.trim().toLowerCase();
    if (!tok) continue;
    if (tok === "odd") {
      for (let p = 1; p <= total; p += 2) out.push(p);
    } else if (tok === "even") {
      for (let p = 2; p <= total; p += 2) out.push(p);
    } else if (tok === "reverse") {
      for (let p = total; p >= 1; p -= 1) out.push(p);
    } else if (tok === "last") {
      out.push(total);
    } else if (tok.includes("-")) {
      const [a, b] = tok.split("-").map((s) => s.trim());
      const start = a === "last" ? total : Number(a);
      const end = b === "" || b === "last" ? total : Number(b);
      if (
        Number.isInteger(start) &&
        Number.isInteger(end) &&
        start >= 1 &&
        end >= start &&
        end <= total
      ) {
        for (let p = start; p <= end; p += 1) out.push(p);
      }
    } else {
      const n = Number(tok);
      if (Number.isInteger(n) && n >= 1 && n <= total) {
        out.push(n);
      }
    }
  }
  return out;
}

export function describeOp(op, pagesVal, count, angle) {
  if (op === "merge") return `Merged ${count} PDFs`;
  if (op === "reorder") return `Reordered (${pagesVal})`;
  if (op === "remove") return `Removed (${pagesVal})`;
  if (op === "extract") return `Extracted (${pagesVal})`;
  if (op === "rotate") {
    return pagesVal
      ? `Rotated ${angle}\u00b0 (${pagesVal})`
      : `Rotated all ${angle}\u00b0`;
  }
  return "Updated document";
}
