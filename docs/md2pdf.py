#!/usr/bin/env python3
"""md2pdf — convertit un rapport Markdown (tables, code, images) en PDF soigné.

Usage :  .venvs/pdf/bin/python docs/md2pdf.py <input.md> [output.pdf]
Dépendance : weasyprint + markdown (venv .venvs/pdf).
Convention : images référencées en relatif par rapport au fichier .md.
"""
import sys, os, re
import markdown
from weasyprint import HTML, CSS

CSS_TEXT = """
@page {
  size: A4;
  margin: 18mm 16mm 20mm 16mm;
  @bottom-center { content: counter(page) " / " counter(pages);
    font-size: 8pt; color: #888; }
  @top-right { content: string(sect); font-size: 8pt; color: #aaa; }
}
body { font-family: 'DejaVu Sans', sans-serif; font-size: 9.5pt;
  line-height: 1.45; color: #1a1a1a; }
h1 { font-size: 17pt; color: #0b3d66; border-bottom: 2.5pt solid #0b3d66;
  padding-bottom: 4pt; margin-top: 0; }
h2 { font-size: 13pt; color: #0b3d66; border-bottom: 1pt solid #cdd8e3;
  padding-bottom: 2pt; margin-top: 16pt; string-set: sect content(); }
h3 { font-size: 11pt; color: #14568c; margin-top: 12pt; }
h4 { font-size: 10pt; color: #14568c; }
blockquote { background: #eef4fa; border-left: 3pt solid #0b3d66;
  margin: 8pt 0; padding: 6pt 10pt; font-size: 9pt; }
blockquote p { margin: 3pt 0; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0; font-size: 8.5pt; }
th { background: #0b3d66; color: white; padding: 3.5pt 6pt; text-align: left; }
td { border: 0.5pt solid #b8c6d3; padding: 3pt 6pt; }
tr:nth-child(even) td { background: #f2f6fa; }
code { font-family: 'DejaVu Sans Mono', monospace; font-size: 8.5pt;
  background: #f0f2f5; padding: 0.5pt 2.5pt; border-radius: 2pt; }
pre { background: #f5f6f8; border: 0.5pt solid #d5dbe2; border-radius: 3pt;
  padding: 6pt 8pt; font-size: 8pt; line-height: 1.35;
  white-space: pre-wrap; word-wrap: break-word; }
pre code { background: none; padding: 0; }
img { max-width: 100%; }
figure, .figure { text-align: center; margin: 10pt 0; page-break-inside: avoid; }
img + br + em, em[style] { font-size: 8.5pt; color: #555; }
hr { border: none; border-top: 1pt solid #cdd8e3; margin: 14pt 0; }
strong { color: #0b3d66; }
ul, ol { margin: 5pt 0; padding-left: 16pt; }
li { margin: 2pt 0; }
"""

def md_to_html(md_path):
    text = open(md_path, encoding='utf-8').read()
    # captions de figures : ![alt](src) -> <figure><img><figcaption>
    def fig(m):
        alt, src = m.group(1), m.group(2)
        abs_src = os.path.abspath(os.path.join(os.path.dirname(md_path), src))
        return (f'<figure><img src="file://{abs_src}">'
                f'<figcaption>{alt}</figcaption></figure>')
    text = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', fig, text)
    body = markdown.markdown(
        text, extensions=['tables', 'fenced_code', 'sane_lists', 'toc'])
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<style>{CSS_TEXT}</style></head><body>{body}</body></html>"""

def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    md_path = os.path.abspath(sys.argv[1])
    out = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else \
        re.sub(r'\.md$', '.pdf', md_path)
    html = md_to_html(md_path)
    HTML(string=html, base_url=os.path.dirname(md_path)).write_pdf(
        out, stylesheets=[CSS(string=CSS_TEXT)])
    print(f'OK : {out}  ({os.path.getsize(out)/1024:.0f} Ko)')

if __name__ == '__main__':
    main()
