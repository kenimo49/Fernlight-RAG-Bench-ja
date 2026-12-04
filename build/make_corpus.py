"""build/src/*.md (作成用の原稿) から、配る形の文書を作る。

配るのは会社で実際に使われる形だけ: Word (.docx)、Excel (.xlsx)、PDF (旧版など)、
社内ポータルのページ (.html)。Markdown は配らない。

使い方: python3 build/make_corpus.py [dirty|clean]
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "build" / "src"
FONT = "IPA明朝"
FONT_GOTHIC = "Noto Sans CJK JP"


def read_src(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    return meta, text[m.end():]


def set_fonts(doc):
    for style in doc.styles:
        if not hasattr(style, "font") or style.font is None:
            continue
        rpr = style.element.get_or_add_rPr()
        fonts = rpr.find(qn("w:rFonts"))
        if fonts is None:
            fonts = OxmlElement("w:rFonts")
            rpr.append(fonts)
        name = FONT_GOTHIC if style.name.startswith(("Heading", "Title")) else FONT
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia"):
            fonts.set(qn(attr), name)
    doc.styles["Normal"].font.size = Pt(10.5)


def add_page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.add_run("－ ")
    run = paragraph.add_run()
    for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText")
            el.text = text
        run._r.append(el)
    paragraph.add_run(" －")


def to_docx(meta, body, out):
    """pandoc で本文を Word にし、ヘッダ・ページ番号・フォントを足す。"""
    with tempfile.TemporaryDirectory() as tmp:
        md = Path(tmp) / "in.md"
        md.write_text(body, encoding="utf-8")
        subprocess.run(["pandoc", str(md), "-f", "gfm+hard_line_breaks", "-o", str(out)], check=True)
    doc = Document(str(out))
    set_fonts(doc)
    for table in doc.tables:
        table.style = doc.styles["Table Grid"] if "Table Grid" in [s.name for s in doc.styles] else table.style
    section = doc.sections[0]
    if meta.get("header"):
        p = section.header.paragraphs[0]
        p.text = meta["header"]
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_page_number(section.footer.paragraphs[0])
    doc.core_properties.author = meta.get("owner", "")
    doc.core_properties.title = meta.get("title", "")
    doc.save(str(out))


def to_pdf(meta, body, out):
    """Word から PDF に書き出したような体裁 (ヘッダ・ページ番号つき) で PDF を作る。

    LibreOffice の docx→PDF は、この環境では libreoffice-core と writer の版ずれで動かないため、
    pandoc で HTML にして WeasyPrint で組む。
    """
    import weasyprint
    with tempfile.TemporaryDirectory() as tmp:
        md = Path(tmp) / "in.md"
        md.write_text(body, encoding="utf-8")
        html = subprocess.run(["pandoc", str(md), "-f", "gfm+hard_line_breaks", "-t", "html"], check=True,
                              capture_output=True, text=True).stdout
    header = meta.get("header", "")
    css = f"""
    @page {{ size: A4; margin: 25mm 22mm 22mm 22mm;
      @top-right {{ content: "{header}"; font-family: '{FONT}'; font-size: 8.5pt; }}
      @bottom-center {{ content: "－ " counter(page) " －"; font-family: '{FONT}'; font-size: 9pt; }} }}
    body {{ font-family: '{FONT}'; font-size: 10.5pt; line-height: 1.7; }}
    h1 {{ font-family: '{FONT_GOTHIC}'; font-size: 15pt; text-align: center; }}
    h2 {{ font-family: '{FONT_GOTHIC}'; font-size: 11.5pt; }}
    p {{ margin: 0.2em 0; }}
    table {{ border-collapse: collapse; margin: 0.6em 0; }}
    th, td {{ border: 0.5pt solid #000; padding: 2pt 6pt; font-size: 9.5pt; }}
    """
    doc = f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{html}</body></html>"
    weasyprint.HTML(string=doc).write_pdf(str(out))


def md_tables(body):
    """本文の Markdown の表を (前置きの行, 行のリスト) で返す。"""
    lines = body.splitlines()
    tables, cur = [], []
    for line in lines:
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not all(set(c) <= set("-: ") for c in cells):
                cur.append(cells)
        elif cur:
            tables.append(cur)
            cur = []
    if cur:
        tables.append(cur)
    return tables


def to_xlsx(meta, body, out):
    """職務権限表のような表を、実際の Excel らしく (表題の結合セル、罫線、注記) 作る。"""
    rows = md_tables(body)[0]
    header, data = rows[0], rows[1:]
    wb = Workbook()
    ws = wb.active
    ws.title = meta.get("sheet", "権限表")
    title = re.search(r"^# (.+)$", body, re.M).group(1)
    ws.cell(row=1, column=1, value=title).font = Font(name=FONT_GOTHIC, size=14, bold=True)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(header) - 1)
    thin = Side(style="thin")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    fill = PatternFill("solid", fgColor="D9E1F2")
    # 1列目の「行」は Excel の行番号にする (原稿の行番号の位置に置く)
    head_row = 9
    for j, h in enumerate(header[1:], start=1):
        c = ws.cell(row=head_row, column=j, value=h)
        c.font, c.fill, c.border = Font(name=FONT_GOTHIC, bold=True), fill, border
        c.alignment = Alignment(horizontal="center")
    prev = None
    for r in data:
        row = int(r[0])
        for j, v in enumerate(r[1:], start=1):
            value = "" if v == "-" else v
            # 区分の列は、上と同じなら空ける (結合セルの代わりによくある書き方)
            if j == 1 and value == prev:
                value = ""
            c = ws.cell(row=row, column=j, value=value)
            c.border = border
            c.font = Font(name=FONT)
            c.alignment = Alignment(wrap_text=True, vertical="top")
        prev = r[1]
    notes = [l for l in body.splitlines() if l.startswith("注")]
    last = max(int(r[0]) for r in data) + 2
    for i, n in enumerate(notes):
        ws.cell(row=last + i, column=1, value=n).font = Font(name=FONT, size=9)
    for col, width in zip("ABCDEFG", (8, 26, 14, 8, 12, 22, 34)):
        ws.column_dimensions[col].width = width
    wb.save(str(out))


def to_html(meta, body, out):
    with tempfile.TemporaryDirectory() as tmp:
        md = Path(tmp) / "in.md"
        md.write_text(body, encoding="utf-8")
        subprocess.run(["pandoc", str(md), "-f", "gfm+hard_line_breaks", "-s", "--metadata", f"title={meta.get('title', '')}",
                        "-o", str(out)], check=True)
    html = out.read_text(encoding="utf-8")
    nav = ('<nav class="portal">FLポータル ＞ 人事総務部 ＞ お知らせ・FAQ　'
           '<a href="#">ホーム</a> | <a href="#">申請</a> | <a href="#">規程集</a> | <a href="#">ヘルプ</a></nav>\n')
    foot = '\n<footer>© Fernlight Inc. 社外秘　このページの内容は掲載時点のものです。</footer>\n'
    html = html.replace("<body>", "<body>\n" + nav).replace("</body>", foot + "</body>")
    out.write_text(html, encoding="utf-8")


TIERS = {"m": range(101, 161), "l": range(101, 251)}  # 規模の段に足す文書の番号 (design/scale-plan.md)


def convert(path, out_dir):
    meta, body = read_src(path)
    fmt = meta["format"].split()[0]
    name = f"{meta['doc_id']}_{meta['title']}"
    name = re.sub(r"[（）()・\s/]", "", name)
    if fmt == "docx":
        to_docx(meta, body, out_dir / f"{name}.docx")
    elif fmt == "pdf":
        to_pdf(meta, body, out_dir / f"{name}.pdf")
    elif fmt == "xlsx":
        to_xlsx(meta, body, out_dir / f"{name}.xlsx")
    elif fmt == "html":
        to_html(meta, body, out_dir / f"{name}.html")
    print(fmt, name)


def main():
    # 引数は 版 (dirty / clean / alias …) か 版_段 (dirty_m / clean_l …)。版だけなら規模 S (v0.1.0 の 74 本)
    arg = sys.argv[1] if len(sys.argv) > 1 else "dirty"
    variant, _, tier = arg.partition("_")
    if tier and tier not in TIERS:
        sys.exit(f"段は {'/'.join(TIERS)} のどれか: {arg}")
    out_dir = ROOT / "corpus" / arg / "files"
    out_dir.mkdir(parents=True, exist_ok=True)
    src = SRC if variant == "dirty" else ROOT / "build" / f"src_{variant}"  # 汚れなし版は build/src_clean
    paths = sorted(src.glob("D*.md"))
    if tier:
        # 足す文書は印の付いた原稿 (build/src_add) から、その版の文を選んで書き出したものを使う
        subprocess.run([sys.executable, str(ROOT / "build" / "render_add.py")], check=True, stdout=subprocess.DEVNULL)
        add = ROOT / "work" / "add" / variant
        want = [add / f"D{n}.md" for n in TIERS[tier]]
        missing = [p.name for p in want if not p.exists()]
        if missing:
            sys.exit(f"段 {tier} の文書がまだない: {' '.join(missing[:10])}{' …' if len(missing) > 10 else ''}")
        paths += want
    for path in paths:
        convert(path, out_dir)


if __name__ == "__main__":
    main()
