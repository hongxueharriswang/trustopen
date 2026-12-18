import csv, io, json, re
from django.utils.html import escape

def _sanitize_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_.-]+", "_", name)[:80] or "session"

def export_markdown(session) -> bytes:
    lines = [f"# {session.title}", "", f"**Model:** {session.ai_model}", ""]
    for e in session.entries.all():
        lines += [f"### {e.timestamp:%Y-%m-%d %H:%M}", "",
                  "**Prompt:**", "", e.prompt, "",
                  "**Response:**", "", e.response, "", "---", ""]
    return "\n".join(lines).encode("utf-8")

def export_html(session) -> bytes:
    parts = [f"<h1>{escape(session.title)}</h1>"]
    for e in session.entries.all():
        parts.append(f"<h3>{e.timestamp:%Y-%m-%d %H:%M}</h3>")
        parts.append(f"<pre>{escape(e.prompt)}</pre><pre>{escape(e.response)}</pre>")
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>"
            f"{escape(session.title)}</title></head><body>{''.join(parts)}</body></html>"
            ).encode("utf-8")

def export_json(session) -> bytes:
    data = {"id": str(session.id), "title": session.title, "model": session.ai_model,
            "entries": [{"timestamp": e.timestamp.isoformat(), "prompt": e.prompt,
                         "response": e.response, "keywords": e.keywords}
                        for e in session.entries.all()]}
    return json.dumps(data, indent=2).encode("utf-8")

def export_csv(session) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["timestamp", "prompt", "response", "keywords", "model"])
    for e in session.entries.all():
        w.writerow([e.timestamp.isoformat(), e.prompt, e.response,
                    ",".join(e.keywords), e.model_name])
    return buf.getvalue().encode("utf-8")

def export_pdf(session) -> bytes:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter)
    styles = getSampleStyleSheet()
    story = [Paragraph(escape(session.title), styles["Title"]), Spacer(1, 12)]
    for e in session.entries.all():
        story.append(Paragraph(e.timestamp.strftime("%Y-%m-%d %H:%M"), styles["Heading3"]))
        story.append(Paragraph(escape(e.prompt).replace("\n", "<br/>"), styles["Code"]))
        story.append(Paragraph(escape(e.response).replace("\n", "<br/>"), styles["Code"]))
        story.append(Spacer(1, 12))
    doc.build(story)
    return buf.getvalue()

EXPORTERS = {
    "md": (export_markdown, "text/markdown", "md"),
    "html": (export_html, "text/html", "html"),
    "json": (export_json, "application/json", "json"),
    "csv": (export_csv, "text/csv", "csv"),
    "pdf": (export_pdf, "application/pdf", "pdf"),
}
