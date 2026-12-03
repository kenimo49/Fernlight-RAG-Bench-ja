"""Hugging Face Datasets に置く形を hf_build/ に組み立てる。

構成 (README.md の YAML の configs で読み分ける):
- corpus   : 版ごとに split (clean / dirty / alias / ver / table / rename / dup)。bench/extract.py で取り出したテキスト
             規模の段 M・L は split <版>_m / <版>_l (S の 74 本を含む全文書)
- queries  : split test (367 問) と dev (24 問)
- qrels    : BEIR 形式 (query-id, corpus-id, score)。corpus-id は文書 ID (根拠のある文書が 1)。
             split dirty / clean は版ごとの根拠に、同じ事実を書いた別の文書 (qa/test-alt-evidence.jsonl) を足したもの。
             その版に根拠の無い質問は行を持たない。split test は v0.1.0 と同じ (根拠を作った文書だけ、版を分けない)
- facts / nodes / edges : 事実の表と関係表 (採点と作問の専用)
- files/<版>/ : 配る原本 (Word・Excel・PDF・HTML)。datasets では読まず、そのまま置く
- files/<版>_add/ : 規模の段で足す文書 (D101〜D250) の原本。M = files/<版>/ + D101〜D160、L = files/<版>/ + 全部

使い方: python3 bench/build_hf.py  (先に bench/extract.py を全部の版で実行しておく)
"""
import csv
import json
import re
import shutil
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "hf_build"
VARIANTS = ["clean", "dirty", "alias", "ver", "table", "rename", "dup"]
TIERS = ["m", "l"]
PERSONAS = {
    "P1": "開発第2部の一般社員 (職位区分4級)。大阪支社勤務。入社2年目",
    "P2": "人事総務部の課長 (職位区分3級)。本社勤務",
    "P3": "営業部の部長 (職位区分2級)。本社勤務",
    "P4": "カスタマーサクセス部の主任 (職位区分4級)。福岡支社勤務。在宅勤務が週3日",
    "P5": "プロダクト部の一般社員 (職位区分4級)。本社勤務。2025年10月入社",
}


def write(table_rows, path, schema=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(table_rows, schema=schema), path)


def queries(path):
    rows = []
    ev_t = pa.list_(pa.struct([("doc_id", pa.string()), ("quote", pa.string())]))
    for l in path.open(encoding="utf-8"):
        q = json.loads(l)
        a = q["answer"]
        ev_by = q.get("evidence_by_variant", {})
        clean_ev = ev_by.get("clean", q["evidence"]) if "clean" in ev_by else q["evidence"]
        rows.append({
            "id": q["qa_id"], "question": q["question"],
            "asker": q.get("asker") or "", "asker_profile": PERSONAS.get(q.get("asker") or "", ""),
            "as_of": q.get("as_of", ""), "qtype": q["qtype"], "position": q.get("position") or "",
            "dirt": q.get("dirt", []),
            "answer_text": a.get("text", ""),
            "answer_keys": a.get("keys", []), "stale_keys": a.get("stale", []),
            "abstain_alts": a.get("abstain_alts", []),
            "unanswerable_kind": a.get("unanswerable_kind", ""),
            "evidence": q["evidence"],
            "evidence_clean": clean_ev if clean_ev is not None else [],
            "evidence_clean_available": clean_ev is not None,
        })
    schema = pa.schema([
        ("id", pa.string()), ("question", pa.string()), ("asker", pa.string()), ("asker_profile", pa.string()),
        ("as_of", pa.string()), ("qtype", pa.string()), ("position", pa.string()), ("dirt", pa.list_(pa.string())),
        ("answer_text", pa.string()), ("answer_keys", pa.list_(pa.list_(pa.string()))),
        ("stale_keys", pa.list_(pa.list_(pa.string()))), ("abstain_alts", pa.list_(pa.string())),
        ("unanswerable_kind", pa.string()), ("evidence", ev_t), ("evidence_clean", ev_t),
        ("evidence_clean_available", pa.bool_()),
    ])
    return rows, schema


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    # corpus (版ごとの split)
    for v in VARIANTS:
        rows = []
        for l in (ROOT / "work" / v / "extracted.jsonl").open(encoding="utf-8"):
            d = json.loads(l)
            rows.append({"_id": d["doc_id"], "file": d["file"], "title": d["file"].split("_", 1)[1].rsplit(".", 1)[0], "text": d["text"]})
        write(rows, OUT / "corpus" / f"{v}.parquet")
        shutil.copytree(ROOT / "corpus" / v / "files", OUT / "files" / v)
    # 規模の段 M・L。テキストは段ごとに全文書、原本は足した文書だけ (L が M を含む) を置き、S と重ねない
    for v in VARIANTS:
        for t in TIERS:
            rows = []
            for l in (ROOT / "work" / f"{v}_{t}" / "extracted.jsonl").open(encoding="utf-8"):
                d = json.loads(l)
                rows.append({"_id": d["doc_id"], "file": d["file"], "title": d["file"].split("_", 1)[1].rsplit(".", 1)[0], "text": d["text"]})
            write(rows, OUT / "corpus" / f"{v}_{t}.parquet")
        add = OUT / "files" / f"{v}_add"
        add.mkdir(parents=True)
        for f in (ROOT / "corpus" / f"{v}_l" / "files").iterdir():
            if int(f.name.split("_", 1)[0][1:]) > 100:
                shutil.copy(f, add / f.name)
    # queries
    for split, p in (("test", "qa/test.jsonl"), ("dev", "qa/dev.jsonl")):
        rows, schema = queries(ROOT / p)
        write(rows, OUT / "queries" / f"{split}.parquet", schema)
    # qrels (BEIR 形式、文書単位)
    qs = [json.loads(l) for l in (ROOT / "qa/test.jsonl").open(encoding="utf-8")]
    rows = []
    for q in qs:
        for doc in sorted({e["doc_id"] for e in q["evidence"]}):
            rows.append({"query-id": q["qa_id"], "corpus-id": doc, "score": 1})
    write(rows, OUT / "qrels" / "test.parquet")
    alts = {}
    p = ROOT / "qa" / "test-alt-evidence.jsonl"
    if p.exists():
        alts = {json.loads(l)["qa_id"]: json.loads(l)["alts"] for l in p.open(encoding="utf-8")}
    for v in ("dirty", "clean"):
        rows = []
        for q in qs:
            ev = q.get("evidence_by_variant", {}).get(v, q["evidence"])
            if not ev:
                continue
            docs = {e["doc_id"] for e in ev}
            docs |= {a["doc_id"] for a in alts.get(q["qa_id"], []) if v in a["variants"] and a["ev_quote"] in {e["quote"] for e in ev}}
            for doc in sorted(docs):
                rows.append({"query-id": q["qa_id"], "corpus-id": doc, "score": 1})
        write(rows, OUT / "qrels" / f"{v}.parquet")
    # graph
    for name in ("facts", "nodes", "edges"):
        with (ROOT / "graph" / f"{name}.csv").open(newline="", encoding="utf-8") as f:
            write(list(csv.DictReader(f)), OUT / "graph" / f"{name}.parquet")
    for f in ("LICENSE", "LICENSE-DATA", "CITATION.cff"):
        shutil.copy(ROOT / f, OUT / f)
    shutil.copy(ROOT / "bench" / "hf_card.md", OUT / "README.md")
    # カードが相対パスで参照する画像を同梱する
    for img in re.findall(r"!\[[^\]]*\]\((?!https?://)([^)]+)\)", (OUT / "README.md").read_text(encoding="utf-8")):
        (OUT / img).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / img, OUT / img)
    n = sum(1 for _ in OUT.rglob("*") if _.is_file())
    print(OUT, n, "files")


if __name__ == "__main__":
    main()
