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
COURSE_TITLE = "Robótica — Grado en Ingeniería de Computadores (E.T.S.I.S.I. - UPM)"
AUTHOR_NAME = "Departamento de Sistemas Informáticos — E.T.S.I.S.I. (UPM)"
TIMEZONE = ZoneInfo("Europe/Madrid")


def strip_basic_tags(text: str) -> str:
    """Elimina etiquetas HTML simples como <i>...</i> para mostrar texto limpio."""
    cleaned = re.sub(r"<[^>]+>", "", str(text))
    return re.sub(r"\s+", " ", cleaned).strip()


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


def extract_slide_metadata(meta: dict) -> list[tuple[str, str]]:
    """Extrae únicamente author, description y keywords."""
    items = []

    author_val = meta.get("author") if meta.get("author") is not None else meta.get("autor")
    if author_val not in (None, ""):
        if isinstance(author_val, list):
            author_str = ", ".join(strip_basic_tags(v) for v in author_val if str(v).strip())
        else:
            author_str = strip_basic_tags(author_val)
        if author_str:
            items.append(("Autor", author_str))

    desc_val = meta.get("description")
    if desc_val not in (None, ""):
        if isinstance(desc_val, list):
            desc_str = " ".join(strip_basic_tags(v) for v in desc_val if str(v).strip())
        else:
            desc_str = strip_basic_tags(desc_val)
        if desc_str:
            items.append(("Descripción", desc_str))

    kw_val = meta.get("keywords")
    if kw_val not in (None, ""):
        if isinstance(kw_val, list):
            kw_str = ", ".join(strip_basic_tags(v) for v in kw_val if str(v).strip())
        else:
            kw_str = strip_basic_tags(kw_val)
        if kw_str:
            items.append(("Keywords", kw_str))

    return items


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

    raw_title = meta.get("title")
    if raw_title:
        title = strip_basic_tags(raw_title)
    else:
        h1 = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
        title = strip_basic_tags(h1.group(1)) if h1 else slug.replace("-", " ").title()

    # Contenidos: usa 'topics' si existe en YAML; si no, toma encabezados # / ## sin duplicar títulos
    topics = meta.get("topics")
    if topics and isinstance(topics, list):
        clean_topics = [strip_basic_tags(t) for t in topics if strip_basic_tags(t)]
    else:
        headings = re.findall(r"^#{1,2}\s+(.+)$", body, re.MULTILINE)
        clean_topics = []
        seen = {title.lower()}
        for h in headings:
            h_clean = strip_basic_tags(h)
            key = h_clean.lower()
            if h_clean and key not in seen:
                seen.add(key)
                clean_topics.append(h_clean)
        clean_topics = clean_topics[:8]

    pdf_rel = f"Slides/{slug}.pdf"
    html_rel = f"Slides/{slug}.html"
    thumb_rel = f"Slides/thumbs/{slug}.png"

    return {
        "slug": slug,
        "order": meta.get("order", 9999),
        "title": title,
        "topics": clean_topics,
        "slide_meta": extract_slide_metadata(meta),
        "updated": get_git_last_updated(filepath),
        "pdf_rel": pdf_rel,
        "html_rel": html_rel,
        "thumb_rel": thumb_rel,
        "has_pdf": os.path.exists(os.path.join(BUILD_DIR, pdf_rel)),
        "has_html": os.path.exists(os.path.join(BUILD_DIR, html_rel)),
        "has_thumb": os.path.exists(os.path.join(BUILD_DIR, thumb_rel)),
    }


def build_html(items: list[dict]) -> str:
    now_dt = datetime.now(TIMEZONE)
    generated_at = now_dt.strftime("%d/%m/%Y %H:%M")
    current_year = now_dt.year
    cards = []

    for item in items:
        topics_html = (
            "<ul>" + "".join(f"<li>{html.escape(t)}</li>" for t in item["topics"]) + "</ul>"
            if item["topics"]
            else "<p class='muted'>Sin secciones listadas.</p>"
        )

        meta_html = ""
        if item["slide_meta"]:
            pills = "".join(
                f'<span class="meta-pill"><strong>{html.escape(k)}:</strong> {html.escape(v)}</span>'
                for k, v in item["slide_meta"]
            )
            meta_html = f'<div class="slide-meta">{pills}</div>'

        target_link = item["html_rel"] if item["has_html"] else item["pdf_rel"]
        if item["has_thumb"]:
            preview_html = f"""
            <div class="preview-col">
              <a href="./{html.escape(target_link)}" target="_blank" rel="noopener">
                <img src="./{html.escape(item['thumb_rel'])}" alt="Captura 16:9 de {html.escape(item['title'])}" loading="lazy" />
              </a>
            </div>
            """
        else:
            preview_html = """
            <div class="preview-col empty-preview">
              <span>Sin captura</span>
            </div>
            """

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

        meta_search = " ".join(f"{k} {v}" for k, v in item["slide_meta"])
        search_blob = html.escape(
            f"{item['title']} {' '.join(item['topics'])} {meta_search}".lower()
        )

        cards.append(f"""
        <article class="card" data-search="{search_blob}">
          <div class="card-top">
            <h2>{html.escape(item['title'])}</h2>
            <span class="date">Actualizado: {item['updated']}</span>
          </div>
          {meta_html}
          <div class="card-grid">
            <div class="topics">
              <strong>Contenidos:</strong>
              {topics_html}
            </div>
            {preview_html}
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
    .wrap {{ max-width: 960px; margin: 0 auto; }}
    header {{ margin-bottom: 1.5rem; }}
    h1 {{ margin: 0 0 0.25rem; font-size: 1.75rem; }}
    .meta {{ color: var(--muted); font-size: 0.9rem; }}
    input[type="search"] {{ width: 100%; padding: 0.75rem 1rem; border: 1px solid var(--border); border-radius: 8px; font-size: 1rem; margin-bottom: 1.5rem; background: #fff; }}
    .list {{ display: grid; gap: 1rem; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 1.25rem; }}
    .card-top {{ display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; flex-wrap: wrap; }}
    .card-top h2 {{ margin: 0; font-size: 1.15rem; }}
    .date {{ font-size: 0.8rem; color: var(--muted); background: #f1f5f9; padding: 0.25rem 0.65rem; border-radius: 999px; }}
    .slide-meta {{ display: flex; flex-wrap: wrap; gap: 0.45rem; margin-top: 0.65rem; }}
    .meta-pill {{ font-size: 0.8rem; color: #334155; background: #f8fafc; border: 1px solid var(--border); padding: 0.25rem 0.6rem; border-radius: 6px; }}
    .card-grid {{ display: grid; grid-template-columns: 1fr 288px; gap: 1.25rem; align-items: start; margin: 0.9rem 0 1rem; }}
    .topics {{ font-size: 0.95rem; }}
    .topics ul {{ margin: 0.35rem 0 0; padding-left: 1.25rem; color: #334155; }}
    .preview-col {{ aspect-ratio: 16 / 9; width: 100%; border: 1px solid var(--border); border-radius: 8px; overflow: hidden; background: #ffffff; }}
    .preview-col a {{ display: block; width: 100%; height: 100%; }}
    .preview-col img {{ display: block; width: 100%; height: 100%; object-fit: contain; }}
    .empty-preview {{ display: flex; align-items: center; justify-content: center; color: var(--muted); font-size: 0.85rem; }}
    .muted {{ color: var(--muted); margin: 0.35rem 0 0; }}
    .actions {{ display: flex; gap: 0.5rem; flex-wrap: wrap; }}
    .btn {{ text-decoration: none; font-size: 0.875rem; padding: 0.45rem 0.85rem; border-radius: 6px; border: 1px solid var(--border); color: var(--text); background: #fff; }}
    .btn.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
    footer.site-footer {{ margin-top: 2.5rem; padding-top: 1.25rem; border-top: 1px solid var(--border); color: var(--muted); font-size: 0.875rem; line-height: 1.5; }}
    footer.site-footer a {{ color: var(--accent); text-decoration: none; }}
    footer.site-footer a:hover {{ text-decoration: underline; }}
    @media (max-width: 720px) {{
      .card-grid {{ grid-template-columns: 1fr; }}
      .preview-col {{ max-width: 320px; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>{html.escape(COURSE_TITLE)}</h1>
      <div class="meta">Última actualización del portal: {generated_at}</div>
    </header>
    <input type="search" id="filter" placeholder="Buscar por título, contenido, autor, descripción o keywords..." />
    <main class="list" id="cards">
      {''.join(cards)}
    </main>
    <footer class="site-footer">
      <p><strong>Copyright &copy; {current_year} {html.escape(AUTHOR_NAME)}.</strong> Este material se distribuye bajo la <strong>Licencia Pública General de GNU versión 3.0 (GPLv3)</strong>.</p>
      <p>Consulta el texto completo de la licencia en <a href="https://www.gnu.org/licenses/gpl-3.0.html" target="_blank" rel="noopener">gnu.org/licenses/gpl-3.0.html</a>.</p>
    </footer>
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