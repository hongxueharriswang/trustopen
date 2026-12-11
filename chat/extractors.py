"""Text extraction from uploaded attachments."""

from __future__ import annotations

import io
import json
from html.parser import HTMLParser
from pathlib import Path

MAX_EXTRACTED_CHARS = 200_000  # per-file cap

TEXT_EXTS = {
    ".txt",
    ".md",
    ".markdown",
    ".rst",
    ".log",
    ".py",
    ".js",
    ".ts",
    ".jsx",
    ".tsx",
    ".java",
    ".kt",
    ".scala",
    ".c",
    ".h",
    ".cpp",
    ".hpp",
    ".cc",
    ".cs",
    ".go",
    ".rs",
    ".rb",
    ".php",
    ".sql",
    ".sh",
    ".bash",
    ".zsh",
    ".ps1",
    ".yaml",
    ".yml",
    ".toml",
    ".ini",
    ".cfg",
    ".conf",
    ".env",
    ".xml",
    ".css",
    ".scss",
    ".sass",
    ".less",
    ".vue",
    ".svelte",
    ".swift",
    ".dart",
    ".lua",
    ".pl",
    ".r",
    ".graphql",
    ".proto",
    ".dockerfile",
    ".gitignore",
    ".editorconfig",
}


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip = True
        elif tag in ("p", "br", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip = False
        elif tag in ("p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "tr"):
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def extract_text(file_path: str, mime: str, filename: str) -> tuple[str, str]:
    """Return (extracted_text, error_message). Error is empty on success."""
    ext = Path(filename).suffix.lower()
    try:
        if ext == ".pdf":
            return _extract_pdf(file_path)
        if ext in (".docx",):
            return _extract_docx(file_path)
        if ext in (".doc",):
            return "", "Legacy .doc format not supported; please save as .docx or PDF."
        if ext in (".html", ".htm"):
            return _extract_html(file_path)
        if ext in (".csv", ".tsv"):
            return _extract_csv(file_path, "\t" if ext == ".tsv" else ",")
        if ext in (".json",):
            return _extract_json(file_path)
        if ext in TEXT_EXTS or ext == "":
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                data = f.read(MAX_EXTRACTED_CHARS + 1)
            if len(data) > MAX_EXTRACTED_CHARS:
                data = (
                    data[:MAX_EXTRACTED_CHARS] + "\n\n[… truncated at 200,000 chars …]"
                )
            return data, ""
        return "", f"Unsupported file type: {ext or '(none)'}"
    except Exception as exc:
        return "", f"Extraction failed: {type(exc).__name__}: {exc}"


# --- extractors ------------------------------------------------------------


def _extract_pdf(path: str) -> tuple[str, str]:
    from pypdf import PdfReader

    reader = PdfReader(path)
    parts: list[str] = []
    total = 0
    for i, page in enumerate(reader.pages, 1):
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        parts.append(f"--- page {i} ---\n{text}")
        total += len(text)
        if total >= MAX_EXTRACTED_CHARS:
            parts.append(f"\n[… truncated at page {i}; {total} chars …]")
            break
    return "\n\n".join(parts).strip(), ""


def _extract_docx(path: str) -> tuple[str, str]:
    from docx import Document

    doc = Document(path)
    parts: list[str] = [p.text for p in doc.paragraphs if p.text.strip()]
    # include tables
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                parts.append(" | ".join(cells))
    text = "\n".join(parts)
    if len(text) > MAX_EXTRACTED_CHARS:
        text = text[:MAX_EXTRACTED_CHARS] + "\n\n[… truncated …]"
    return text, ""


def _extract_html(path: str) -> tuple[str, str]:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        raw = f.read()
    parser = _HTMLTextExtractor()
    try:
        parser.feed(raw)
    except Exception:
        pass
    text = "".join(parser.parts)
    # collapse excessive blank lines
    lines = [ln.rstrip() for ln in text.splitlines()]
    text = "\n".join(ln for ln in lines if ln.strip())
    if len(text) > MAX_EXTRACTED_CHARS:
        text = text[:MAX_EXTRACTED_CHARS] + "\n\n[… truncated …]"
    return text, ""


def _extract_csv(path: str, sep: str) -> tuple[str, str]:
    import csv

    buf = io.StringIO()
    with open(path, "r", encoding="utf-8", errors="replace", newline="") as f:
        sample = f.read(4096)
        f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(f, dialect)
        rows = 0
        for row in reader:
            buf.write(" | ".join(row) + "\n")
            rows += 1
            if buf.tell() > MAX_EXTRACTED_CHARS or rows > 5000:
                buf.write(f"\n[… truncated after {rows} rows …]")
                break
    return buf.getvalue(), ""


def _extract_json(path: str) -> tuple[str, str]:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        raw = f.read(MAX_EXTRACTED_CHARS + 1)
    try:
        obj = json.loads(raw)
        pretty = json.dumps(obj, indent=2, ensure_ascii=False)
    except json.JSONDecodeError:
        pretty = raw
    if len(pretty) > MAX_EXTRACTED_CHARS:
        pretty = pretty[:MAX_EXTRACTED_CHARS] + "\n\n[… truncated …]"
    return pretty, ""
