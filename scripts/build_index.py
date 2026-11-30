import os
import re
import glob
import html
import subprocess
from datetime import datetime
from zoneinfo import ZoneInfo
import yaml

SLIDES_DIR = "Slides"
BUILD_DIR = "build"
COURSE_TITLE = "Diapositivas de la Asignatura"
TIMEZONE = ZoneInfo("Europe/Madrid")


def get_git_last_updated(filepath: str) -> str:
    """Devuelve la fecha del último commit que modificó el archivo."""
    res = subprocess.run(
        ["git", "log", "-1", "--format=%cI", "--", filepath],
        capture_output=True,
        text=True,
        check=False,
    )
    iso_str = res.stdout.strip()
    if not iso_str:
        dt = datetime.now(TIMEZONE)
    else:
        dt = datetime.fromisoformat(iso_str).astimezone(TIMEZONE)
    return dt.strftime("%d/%m/%Y")


def parse_slide_md(filepath: str) -> dict:
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    meta = {}
    body = content

    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", content, re.DOTALL)
    if match:
        meta = yaml.safe_load(match.group(1)) or {}
        body = match.group(2)

    slug = os.path.splitext(os.path.basename(filepath))[0]

    title = meta.get("title")
    if not title:
        h1 = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
        title = h1.group(1).strip() if h1 else slug.replace("-", " ").title()

    topics = meta.get("topics")
    if not topics:
        headings = re.findall(r"^#{1,2}\s+(.+)$", body, re.MULTILINE)
        topics = [h.strip() for h in headings if h.strip() != title][:8]

    pdf_rel = f"Slides/{slug}.pdf"
    html_rel = f"Slides/{slug}.html"

    return {
        "slug": slug,
        "order": meta.get("order", 9999),
        "title": title,
        "topics": topics or [],
        "updated": get_git_last_updated(filepath),
        "pdf_rel": pdf_rel,
        "html_rel": html_rel,
        "has_pdf": os.path.exists(os.path.join(BUILD_DIR, pdf_rel)),
        "has_html": os.path.exists(os.path.join(BUILD_DIR, html_rel)),
    }


def build_html(items: list[dict]) -> str:
    generated_at = datetime.now(TIMEZONE).strftime("%d/%m/%Y %H:%M")
    cards = []

    for item in items:
        topics_html = (
            "<ul>" + "".join(f"<li>{html.escape(str(t))}</li>" for t in item["topics"]) + "</ul>"
            if item["topics"]
            else "<p class='muted'>Sin temas listados.</p>"
        )

        actions = []
        if item["has_pdf"]:
            actions.append(
                f'<a class="btn primary" href="./{html.escape(item["pdf_rel"])}" target="_blank" rel="noopener">Abrir PDF</a>'
            )
            actions.append(
                f'<a class="btn" href="./{html.escape(item["pdf_rel"])}" download>Descargar PDF</a>'
            )
        if item["has_html"]:
            actions.append(
                f'<a class="btn" href="./{html.escape(item["html_rel"])}" target="_blank" rel="noopener">Ver diapositivas (HTML)</a>'
            )

        search_blob = html.escape(
            f"{item['title']} {' '.join(map(str, item['topics']))}".lower()
        )

        cards.append(f"""
        <article class="card" data-search="{search_blob}">
          <div class="card-top">
            <h2>{html.escape(str(item['title']))}</h2>
            <span class="date">Actualizado: {item['updated']}</span>
          </div>
          <div class="topics">
            <strong>Contenidos:</strong>
            {topics_html}
          </div>
          <div class="actions">
            {''.join(actions)}
          </div>
        </article>
        """)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(COURSE_TITLE)}</title>
  <style>
    :root {{ --bg: #f8fafc; --card: #fff; --text: #0f172a; --muted: #64748b; --accent: #2563eb; --border: #e2e8f0; }}
    * {{ box-sizing: border-box; }}
    body {{ font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 2rem 1rem; }}
    .wrap {{ max-width: 900px; margin: 0 auto; }}
    header {{ margin-bottom: 1.5rem; }}
    h1 {{ margin: 0 0 0.25rem; font-size: 1.75rem; }}
    .meta {{ color: var(--muted); font-size: 0.9rem; }}
    input[type="search"] {{ width: 100%; padding: 0.75rem 1rem; border: 1px solid var(--border); border-radius: 8px; font-size: 1rem; margin-bottom: 1.5rem; background: #fff; }}
    .list {{ display: grid; gap: 1rem; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 1.25rem; }}
    .card-top {{ display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; flex-wrap: wrap; }}
    .card-top h2 {{ margin: 0; font-size: 1.15rem; }}
    .date {{ font-size: 0.8rem; color: var(--muted); background: #f1f5f9; padding: 0.25rem 0.65rem; border-radius: 999px; }}
    .topics {{ margin: 0.8rem 0 1rem; font-size: 0.95rem; }}
    .topics ul {{ margin: 0.35rem 0 0; padding-left: 1.25rem; color: #334155; }}
    .muted {{ color: var(--muted); margin: 0.35rem 0 0; }}
    .actions {{ display: flex; gap: 0.5rem; flex-wrap: wrap; }}
    .btn {{ text-decoration: none; font-size: 0.875rem; padding: 0.45rem 0.85rem; border-radius: 6px; border: 1px solid var(--border); color: var(--text); background: #fff; }}
    .btn.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>{html.escape(COURSE_TITLE)}</h1>
      <div class="meta">Última actualización del portal: {generated_at}</div>
    </header>
    <input type="search" id="filter" placeholder="Buscar por título o contenido..." />
    <main class="list" id="cards">
      {''.join(cards)}
    </main>
  </div>
  <script>
    const input = document.getElementById('filter');
    const cards = document.querySelectorAll('.card');
    input.addEventListener('input', () => {{
      const q = input.value.toLowerCase().trim();
      cards.forEach(card => {{
        card.style.display = card.dataset.search.includes(q) ? '' : 'none';
      }});
    }});
  </script>
</body>
</html>"""


def main():
    os.makedirs(BUILD_DIR, exist_ok=True)
    md_files = sorted(
        f for f in glob.glob(os.path.join(SLIDES_DIR, "*.md"))
        if os.path.basename(f).lower() != "readme.md"
    )
    items = [parse_slide_md(f) for f in md_files]
    items.sort(key=lambda x: (x["order"], x["slug"]))

    with open(os.path.join(BUILD_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_html(items))


if __name__ == "__main__":
    main()