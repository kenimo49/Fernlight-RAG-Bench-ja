"""配った文書 (Word・Excel・PDF・HTML) からテキストを取り出す。基準の取り出し方の1つで、正解ではない。

使う人は自分のやり方で取り出してよい。採点は根拠の文字列で照合するので、取り出し方が違っても比べられる。
"""
import json
import re
import subprocess
from pathlib import Path

from bs4 import BeautifulSoup
from docx import Document
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parent.parent


def _runs_text(el):
    parts = []
    for t in el.iter():
        if t.tag.endswith("}t"):
            parts.append(t.text or "")
        elif t.tag.endswith("}br"):
            parts.append("\n")
    return "".join(parts)


def from_docx(path):
    doc = Document(str(path))
    out = []
    # 本文と表を出てくる順に並べる
    body = doc.element.body
    for el in body.iterchildren():
        tag = el.tag.split("}")[1]
        if tag == "p":
            text = _runs_text(el)
            if text.strip():
                out.append(text)
        elif tag == "tbl":
            for row in el.iter():
                if row.tag.endswith("}tr"):
                    cells = []
                    for cell in row.iterchildren():
                        if cell.tag.endswith("}tc"):
                            cells.append(_runs_text(cell).replace("\n", " "))
                    out.append(" | ".join(cells))
    return "\n".join(out)


def from_xlsx(path):
    wb = load_workbook(str(path), data_only=True)
    out = []
    for ws in wb.worksheets:
        out.append(f"[シート: {ws.title}]")
        for row in ws.iter_rows(values_only=True):
            cells = ["" if v is None else str(v) for v in row]
            if any(cells):
                out.append(" | ".join(cells).rstrip(" |"))
    return "\n".join(out)


def from_pdf(path):
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], check=True,
                          capture_output=True, text=True).stdout


def from_html(path):
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    for t in soup(["script", "style"]):
        t.decompose()
    text = soup.get_text("\n")
    return re.sub(r"\n\s*\n+", "\n", text).strip()


READERS = {".docx": from_docx, ".xlsx": from_xlsx, ".pdf": from_pdf, ".html": from_html}


def extract(variant="dirty"):
    files = sorted((ROOT / "corpus" / variant / "files").iterdir())
    docs = []
    for f in files:
        if f.suffix not in READERS:
            continue
        doc_id = f.name.split("_")[0]
        docs.append({"doc_id": doc_id, "file": f.name, "text": READERS[f.suffix](f)})
    return docs


if __name__ == "__main__":
    import sys
    variant = sys.argv[1] if len(sys.argv) > 1 else "dirty"
    out = ROOT / "work" / variant / "extracted.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    docs = extract(variant)
    with out.open("w", encoding="utf-8") as fp:
        for d in docs:
            fp.write(json.dumps(d, ensure_ascii=False) + "\n")
    print(out, len(docs), sum(len(d["text"]) for d in docs), "chars")
