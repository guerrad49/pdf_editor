# PDF Editor

A lightweight command-line tool for splitting, merging, reordering, removing,
extracting, rotating, and inspecting PDF pages using
**[pypdf](https://pypi.org/project/pypdf/)**. A 10-page `sample.pdf` file is
included for manual and automated testing.

---

## Project Structure

```text
.
├── pdf_editor/
│   ├── __init__.py          # Public API exports
│   ├── __main__.py          # Entry point for `python -m pdf_editor`
│   ├── cli.py               # Argument parsing and command dispatch
│   ├── exceptions.py        # PdfEditorError definition
│   ├── io.py                # PDF loading, metadata copy, atomic writes
│   ├── operations.py        # Split, merge, reorder, remove, extract, rotate, info
│   ├── pages.py             # Page specification parsing and validation
│   └── web/
│       ├── __init__.py      # Exports create_app and run_server
│       ├── app.py           # Flask app factory, API routes, and `pdf-editor-web`
│       ├── templates/
│       │   └── index.html   # Page markup and flash-free theme initializer
│       └── static/
│           ├── styles.css   # Light/dark theme tokens and layout styles
│           └── js/          # Native ES modules (main, pages, state, ui)
├── tests/
│   ├── conftest.py          # Shared pytest fixtures
│   ├── helpers.py           # Test PDF builders and assertions
│   ├── test_cli.py          # CLI, __main__, and script integration tests
│   ├── test_io.py           # File loading, encryption, and write tests
│   ├── test_operations.py   # PDF operation tests
│   ├── test_pages.py        # Page parsing and validation tests
│   └── test_web.py          # Flask web UI and API endpoint tests
├── pyproject.toml           # Package metadata, scripts, and pytest config
└── sample.pdf
```

---

## Setup

Requires Python 3.10+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Once installed, run the CLI with `pdf-editor` (or `python -m pdf_editor`),
or launch the web app with `pdf-editor-web`.

---

## Web App

Launch the local Flask web interface (with drag-and-drop uploads, automatic
page counts, clickable page chips, editable download filename, chained edits
with Undo/Redo/Reset and history jump, live PDF preview, and a light/dark mode
toggle):

```bash
pdf-editor-web --open
# Optional flags:
pdf-editor-web --host 127.0.0.1 --port 8000 --open
```

Without `--open`, visit `http://127.0.0.1:5000` in your browser.

---

## CLI Operations

Exactly one operation flag must be provided per invocation. By default,
existing output files are protected from accidental overwrites; pass
`-f` / `--force` to overwrite.

1. **Split (`-s`, `--split`)**

   Saves each page of the input PDF as a separate file named
   `<stem>_page##.pdf` (zero-padded dynamically for 100+ page PDFs).
   Use `-O` / `--output` to write into a specific directory.

   ```bash
   pdf-editor sample.pdf -s
   pdf-editor sample.pdf -s -O pages/
   ```

2. **Merge (`-m`, `--merge PDF [PDF ...]`)**

   Combines the main PDF with one or more additional PDFs and writes
   `merged_file.pdf` in the first file's directory (or the path given to `-O`).
   *Note: Shell glob patterns can be used to match multiple files.*

   ```bash
   pdf-editor doc1.pdf -m doc2.pdf doc3.pdf
   pdf-editor test_page01.pdf -m test_page0[4-8].pdf -O combined.pdf
   ```

3. **Reorder (`-o`, `--reorder PAGES`)**

   Permutes a subset of 1-indexed pages in-place among their existing slots
   and writes `<stem>_reordered.pdf`. Supports explicit comma lists as well as
   `last` and `reverse`:

   ```bash
   pdf-editor sample.pdf -o '6,2,4'
   pdf-editor sample.pdf -o 'last,1'
   pdf-editor sample.pdf -o reverse
   ```

4. **Remove (`-r`, `--remove PAGES`)**

   Deletes specific 1-indexed pages, inclusive ranges, open-ended ranges
   (`6-`, `6-last`), or keywords (`last`, `odd`, `even`) and writes
   `<stem>_fixed.pdf`.

   ```bash
   pdf-editor sample.pdf -r '2,4-6,8-'
   pdf-editor sample.pdf -r even
   ```

5. **Extract (`-e`, `--extract PAGES`)**

   Extracts specific 1-indexed pages, ranges, or keywords (`odd`, `even`,
   `reverse`, `last`, `5-`) in the given order and writes
   `<stem>_extracted.pdf`.

   ```bash
   pdf-editor sample.pdf -e '1-3,7-'
   pdf-editor sample.pdf -e odd
   ```

6. **Rotate (`--rotate {90,180,270}`)**

   Rotates all pages (or only those listed via `--pages`) clockwise and writes
   `<stem>_rotated.pdf`.

   ```bash
   pdf-editor sample.pdf --rotate 90
   pdf-editor sample.pdf --rotate 180 --pages '1,3-5'
   ```

7. **Info (`-i`, `--info`)**

   Prints the page count, encryption status, and metadata of a PDF.

   ```bash
   pdf-editor sample.pdf -i
   ```

---

## Global Options

| Flag | Description |
| :--- | :--- |
| `-O`, `--output PATH` | Custom output file path (or output directory for `--split`). |
| `--pages PAGES` | 1-indexed page list/ranges to target with `--rotate`. |
| `-f`, `--force` | Overwrite existing output file(s). |
| `-p`, `--password PASSWORD` | Password for encrypted input PDFs (owner-only PDFs with an empty user password open automatically). |
| `--compress` | Compress page content streams before writing output. |

---

## Running Tests

```bash
pytest
```
