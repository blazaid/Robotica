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
README_FILE = "README.md"
COURSE_TITLE = "Robótica — Grado en Ingeniería de Computadores (E.T.S.I.S.I. - UPM)"
AUTHOR_NAME = "Departamento de Sistemas Informáticos — E.T.S.I.S.I. (UPM)"
REPO_URL = "https://github.com/tu-usuario/tu-repositorio"  # Cambia por la URL de tu repo
TIMEZONE = ZoneInfo("Europe/Madrid")

BLOCK_HTML_TAGS = (
    "table",
    "thead",
    "tbody",
    "tfoot",
    "tr",
    "th",
    "td",
    "div",
    "details",
    "summary",
    "blockquote",
    "figure",
    "figcaption",
)


def strip_basic_tags(text: str) -> str:
    """Elimina etiquetas HTML simples como <i>...</i> para mostrar texto limpio."""
    cleaned = re.sub(r"<[^>]+>", "", str(text))
    return re.sub(r"\s+", " ", cleaned).strip()


def format_inline_md(text: str) -> str:
    """Convierte enlaces [texto](url), negrita, cursiva y código inline básicos a HTML seguro."""
    placeholders: list[str] = []

    def stash(raw_html: str) -> str:
        placeholders.append(raw_html)
        return f"@@MDTOKEN{len(placeholders) - 1}@@"

    def repl_link(m: re.Match) -> str:
        label = html.escape(m.group(1).strip())
        href = m.group(2).strip()
        if href.startswith(("http://", "https://", "./", "../", "/")):
            safe_href = html.escape(href, quote=True)
            return stash(f'<a href="{safe_href}" target="_blank" rel="noopener">{label}</a>')
        return label

    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", repl_link, text)
    s = re.sub(r"`([^`]+)`", lambda m: stash(f"<code>{html.escape(m.group(1))}</code>"), s)

    escaped = html.escape(s)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"__(.+?)__", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    escaped = re.sub(r"(?<!_)_([^_]+)_(?!_)", r"<em>\1</em>", escaped)

    for idx, raw in enumerate(placeholders):
        escaped = escaped.replace(f"@@MDTOKEN{idx}@@", raw)
    return escaped


def readme_to_html(filepath: str) -> str:
    """Convierte el README.md del repositorio a HTML estructurado, respetando bloques HTML."""
    if not os.path.exists(filepath):
        return "<p class='muted'>No se ha encontrado el archivo <code>README.md</code> en el repositorio.</p>"

    with open(filepath, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()

    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                lines = lines[i + 1 :]
                break

    out: list[str] = []
    in_code = False
    code_lines: list[str] = []
    in_raw_html = False
    raw_html_lines: list[str] = []
    raw_tag_name = ""
    in_ul = False
    in_ol = False
    para_lines: list[str] = []

    def close_para():
        nonlocal para_lines
        if para_lines:
            joined = " ".join(line.strip() for line in para_lines if line.strip())
            if joined:
                out.append(f"<p>{format_inline_md(joined)}</p>")
            para_lines = []

    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def starts_raw_html_block(s: str) -> str | None:
        m = re.match(r"^<([a-zA-Z0-9]+)(?:\s|>|/)", s)
        if not m:
            return None
        tag = m.group(1).lower()
        return tag if tag in BLOCK_HTML_TAGS else None

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("```"):
            close_para()
            close_lists()
            if not in_code:
                in_code = True
                code_lines = []
            else:
                out.append(f"<pre><code>{html.escape(chr(10).join(code_lines))}</code></pre>")
                in_code = False
            continue

        if in_code:
            code_lines.append(line)
            continue

        if in_raw_html:
            raw_html_lines.append(line)
            if re.search(rf"</{re.escape(raw_tag_name)}\s*>", stripped, re.IGNORECASE):
                out.append("\n".join(raw_html_lines))
                in_raw_html = False
                raw_html_lines = []
                raw_tag_name = ""
            continue

        tag_found = starts_raw_html_block(stripped)
        if tag_found:
            close_para()
            close_lists()
            if re.search(rf"</{re.escape(tag_found)}\s*>", stripped, re.IGNORECASE):
                out.append(line)
            else:
                in_raw_html = True
                raw_tag_name = tag_found
                raw_html_lines = [line]
            continue

        if not stripped:
            close_para()
            close_lists()
            continue

        heading_match = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if heading_match:
            close_para()
            close_lists()
            level = min(len(heading_match.group(1)) + 1, 5)
            out.append(f"<h{level}>{format_inline_md(heading_match.group(2).strip())}</h{level}>")
            continue

        ul_match = re.match(r"^[-*+]\s+(.+)$", stripped)
        if ul_match:
            close_para()
            if in_ol:
                out.append("</ol>")
                in_ol = False
            if not in_ul:
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{format_inline_md(ul_match.group(1).strip())}</li>")
            continue

        ol_match = re.match(r"^\d+\.\s+(.+)$", stripped)
        if ol_match:
            close_para()
            if in_ul:
                out.append("</ul>")
                in_ul = False
            if not in_ol:
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{format_inline_md(ol_match.group(1).strip())}</li>")
            continue

        para_lines.append(stripped)

    if in_raw_html and raw_html_lines:
        out.append("\n".join(raw_html_lines))
    if in_code:
        out.append(f"<pre><code>{html.escape(chr(10).join(code_lines))}</code></pre>")
    close_para()
    close_lists()

    return "\n".join(out) if out else "<p class='muted'>El archivo <code>README.md</code> está vacío.</p>"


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
        "anchor_id": f"tema-{re.sub(r'[^a-zA-Z0-9_-]+', '-', slug)}",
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


def build_html(items: list[dict], readme_html: str) -> str:
    now_dt = datetime.now(TIMEZONE)
    generated_at = now_dt.strftime("%d/%m/%Y %H:%M")
    current_year = now_dt.year
    safe_repo_url = html.escape(REPO_URL, quote=True)

    sidebar_slide_links = "\n".join(
        f'<li><a href="#{html.escape(item["anchor_id"])}">{html.escape(item["title"])}</a></li>'
        for item in items
    )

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
        <article class="card" id="{html.escape(item['anchor_id'])}" data-search="{search_blob}">
          <div class="card-top">
            <h3>{html.escape(item['title'])}</h3>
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
    html {{ scroll-behavior: smooth; }}
    body {{ font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 2rem 1rem; }}
    .layout {{ max-width: 1180px; margin: 0 auto; display: grid; grid-template-columns: 260px 1fr; gap: 2rem; align-items: start; }}
    .sidebar {{ position: sticky; top: 1.5rem; background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 1.2rem; }}
    .sidebar-title {{ font-size: 0.85rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); margin: 0 0 0.65rem; }}
    .sidebar input[type="search"] {{ width: 100%; padding: 0.65rem 0.75rem; border: 1px solid var(--border); border-radius: 8px; font-size: 0.92rem; margin-bottom: 1.15rem; background: #fff; }}
    .nav-list {{ list-style: none; padding: 0; margin: 0 0 1.15rem; display: grid; gap: 0.3rem; }}
    .nav-list a {{ display: block; padding: 0.38rem 0.55rem; border-radius: 6px; color: var(--text); text-decoration: none; font-size: 0.9rem; font-weight: 500; }}
    .nav-list a:hover {{ background: #f1f5f9; color: var(--accent); }}
    .nav-sublist {{ list-style: none; padding-left: 0.75rem; margin: 0.25rem 0 0.5rem; border-left: 2px solid var(--border); display: grid; gap: 0.25rem; }}
    .nav-sublist a {{ display: block; padding: 0.25rem 0.45rem; border-radius: 6px; color: var(--muted); text-decoration: none; font-size: 0.82rem; }}
    .nav-sublist a:hover {{ color: var(--accent); background: #f8fafc; }}
    .content {{ min-width: 0; }}
    header {{ margin-bottom: 2rem; }}
    h1 {{ margin: 0 0 0.25rem; font-size: 1.75rem; }}
    .meta {{ color: var(--muted); font-size: 0.9rem; }}
    details.collapsible {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 1.35rem 1.5rem; margin-bottom: 2.75rem; scroll-margin-top: 1.5rem; }}
    details.collapsible > summary {{ list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 1rem; font-size: 1.3rem; font-weight: 700; color: var(--text); user-select: none; }}
    details.collapsible > summary::-webkit-details-marker {{ display: none; }}
    details.collapsible > summary::after {{ content: "▾"; font-size: 1.1rem; color: var(--muted); transition: transform 0.2s ease; }}
    details.collapsible:not([open]) > summary::after {{ transform: rotate(-90deg); }}
    details.collapsible[open] > summary {{ margin-bottom: 1.1rem; padding-bottom: 0.75rem; border-bottom: 1px solid var(--border); }}
    .readme-body {{ font-size: 0.95rem; line-height: 1.6; color: #334155; }}
    .readme-body h3, .readme-body h4, .readme-body h5 {{ margin: 1rem 0 0.4rem; color: var(--text); }}
    .readme-body p {{ margin: 0.5rem 0; }}
    .readme-body ul, .readme-body ol {{ margin: 0.4rem 0; padding-left: 1.35rem; }}
    .readme-body pre {{ background: #0f172a; color: #f8fafc; padding: 0.85rem 1rem; border-radius: 8px; overflow-x: auto; font-size: 0.85rem; }}
    .readme-body code {{ background: #f1f5f9; padding: 0.1rem 0.35rem; border-radius: 4px; font-size: 0.88em; }}
    .readme-body pre code {{ background: none; padding: 0; color: inherit; }}
    .readme-body table {{ width: 100%; border-collapse: collapse; margin: 0.85rem 0 1.1rem; font-size: 0.92rem; }}
    .readme-body th, .readme-body td {{ border: 1px solid var(--border); padding: 0.5rem 0.75rem; text-align: left; }}
    .readme-body th {{ background: #f8fafc; color: var(--text); font-weight: 600; width: 34%; }}
    .list {{ display: grid; gap: 1.15rem; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 1.25rem; scroll-margin-top: 1.5rem; }}
    .card-top {{ display: flex; justify-content: space-between; align-items: baseline; gap: 1rem; flex-wrap: wrap; }}
    .card-top h3 {{ margin: 0; font-size: 1.15rem; }}
    .date {{ font-size: 0.8rem; color: var(--muted); background: #f1f5f9; padding: 0.25rem 0.65rem; border-radius: 999px; }}
    .slide-meta {{ display: flex; flex-wrap: wrap; gap: 0.45rem; margin-top: 0.65rem; }}
    .meta-pill {{ font-size: 0.8rem; color: #334155; background: #f8fafc; border: 1px solid var(--border); padding: 0.25rem 0.6rem; border-radius: 6px; }}
    .card-grid {{ display: grid; grid-template-columns: 1fr 288px; gap: 1.25rem; align-items: start; margin: 0.9rem 0 1rem; }}
    .topics {{ font-size: 0.95rem; }}
    .topics ul {{ margin: 0.35rem 0 0; padding-left: 1.25rem; color: #334155; }}
    .preview-col {{ width: 100%; border: 1px solid var(--border); border-radius: 8px; overflow: hidden; background: #ffffff; }}
    .preview-col a {{ display: block; width: 100%; }}
    .preview-col img {{ display: block; width: 100%; height: auto; aspect-ratio: 16 / 9; object-fit: cover; }}
    .empty-preview {{ aspect-ratio: 16 / 9; display: flex; align-items: center; justify-content: center; color: var(--muted); font-size: 0.85rem; }}
    .muted {{ color: var(--muted); margin: 0.35rem 0 0; }}
    .actions {{ display: flex; gap: 0.5rem; flex-wrap: wrap; margin-top: 0.75rem; }}
    .btn {{ text-decoration: none; font-size: 0.875rem; padding: 0.45rem 0.85rem; border-radius: 6px; border: 1px solid var(--border); color: var(--text); background: #fff; }}
    .btn.primary {{ background: var(--accent); border-color: var(--accent); color: #fff; }}
    .contribute-box p {{ margin: 0.5rem 0; color: #334155; line-height: 1.55; }}
    .contribute-box ol {{ margin: 0.5rem 0 1rem; padding-left: 1.35rem; color: #334155; line-height: 1.55; }}
    footer.site-footer {{ margin-top: 2.75rem; padding-top: 1.25rem; border-top: 1px solid var(--border); color: var(--muted); font-size: 0.875rem; line-height: 1.5; }}
    footer.site-footer a {{ color: var(--accent); text-decoration: none; }}
    footer.site-footer a:hover {{ text-decoration: underline; }}
    @media (max-width: 860px) {{
      .layout {{ grid-template-columns: 1fr; }}
      .sidebar {{ position: static; }}
    }}
    @media (max-width: 720px) {{
      .card-grid {{ grid-template-columns: 1fr; }}
      .preview-col {{ max-width: 320px; }}
    }}
  </style>
</head>
<body>
  <div class="layout">
    <aside class="sidebar" aria-label="Navegación y búsqueda">
      <div class="sidebar-title">Buscar</div>
      <input type="search" id="filter" placeholder="Buscar diapositivas..." />
      <div class="sidebar-title">Secciones</div>
      <ul class="nav-list">
        <li><a href="#descripcion-asignatura">Descripción de la asignatura</a></li>
        <li><a href="#diapositivas">Diapositivas</a></li>
        <li><a href="#contribuir">Contribuir</a></li>
      </ul>
      <div class="sidebar-title">Temas</div>
      <ul class="nav-sublist">
        {sidebar_slide_links}
      </ul>
    </aside>

    <div class="content">
      <header>
        <h1>{html.escape(COURSE_TITLE)}</h1>
        <div class="meta">Última actualización del portal: {generated_at}</div>
      </header>

      <details class="collapsible" id="descripcion-asignatura" open>
        <summary>Descripción de la asignatura</summary>
        <div class="readme-body">
          {readme_html}
        </div>
      </details>

      <details class="collapsible" id="diapositivas" open>
        <summary>Diapositivas</summary>
        <main class="list" id="cards">
          {''.join(cards)}
        </main>
      </details>

      <details class="collapsible contribute-box" id="contribuir" open>
        <summary>Contribuir</summary>
        <p>Todo el material de la asignatura (diapositivas, estilos, imágenes y recursos) se mantiene en el repositorio de GitHub: <a href="{safe_repo_url}" target="_blank" rel="noopener">{html.escape(REPO_URL)}</a>.</p>
        <p>Si detectas erratas, quieres proponer mejoras o deseas añadir nuevo contenido útil para el curso, animamos al alumnado a participar mediante una <strong>Pull Request</strong>:</p>
        <ol>
          <li>Haz un <em>fork</em> del repositorio y crea una rama nueva con tus cambios.</li>
          <li>Añade o edita el material correspondiente siguiendo el formato de la asignatura.</li>
          <li>Abre una <em>Pull Request</em> explicando brevemente la aportación para su revisión.</li>
        </ol>
        <div class="actions">
          <a class="btn primary" href="{safe_repo_url}" target="_blank" rel="noopener">Ir al repositorio en GitHub</a>
          <a class="btn" href="{safe_repo_url}/pulls" target="_blank" rel="noopener">Ver Pull Requests</a>
        </div>
      </details>

      <footer class="site-footer">
        <p><strong>Copyright &copy; {current_year} {html.escape(AUTHOR_NAME)}.</strong> Este material se distribuye bajo la <strong>Licencia Pública General de GNU versión 3.0 (GPLv3)</strong>.</p>
        <p>Consulta el texto completo de la licencia en <a href="[https://www.gnu.org/licenses/gpl-3.0.html](https://www.gnu.org/licenses/gpl-3.0.html)" target="_blank" rel="noopener">gnu.org/licenses/gpl-3.0.html</a>.</p>
      </footer>
    </div>
  </div>
  <script>
    const input = document.getElementById('filter');
    const cards = document.querySelectorAll('.card');
    const slidesDetails = document.getElementById('diapositivas');
    input.addEventListener('input', () => {{
      const q = input.value.toLowerCase().trim();
      if (q && slidesDetails) slidesDetails.open = true;
      cards.forEach(card => {{
        card.style.display = card.dataset.search.includes(q) ? '' : 'none';
      }});
    }});

    document.querySelectorAll('.sidebar a[href^="#"]').forEach(link => {{
      link.addEventListener('click', () => {{
        const targetId = link.getAttribute('href').slice(1);
        const targetEl = document.getElementById(targetId);
        if (!targetEl) return;
        const parentDetails = targetEl.closest('details');
        if (parentDetails) parentDetails.open = true;
        if (targetEl.tagName === 'DETAILS') targetEl.open = true;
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
    readme_html = readme_to_html(README_FILE)

    with open(os.path.join(BUILD_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_html(items, readme_html))


if __name__ == "__main__":
    main()