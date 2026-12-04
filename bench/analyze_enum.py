"""「全部挙げる」の新しい問 (issue #4) を S・M・L で比べる。

results/<name>-run{1,2}/{dirty,clean}{,_m,_l}/<method>.jsonl を読む。<name>-patch-run1 があれば、その問の回答で 1 回目を置き換える
(1 回目のあとに質問の文を直した問)。既存の enumerate 15 問は results/scale-run{1,2} と results/scale-patch-run{1,2} から並べる。

使い方: python3 bench/analyze_enum.py enum
"""
import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze import load  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
METHODS = ["full", "hybrid", "bm25", "vector", "none"]
NAMES = {"full": "まるごと", "hybrid": "hybrid", "bm25": "BM25", "vector": "ベクトル", "none": "検索なし"}
TIERS = [("", "S"), ("_m", "M"), ("_l", "L")]


def runs_of(name, variant, method, qas):
    out = []
    for r in ("run1", "run2"):
        d = load(name, r, variant, method, qas, {})
        if d is None:
            continue
        p = load(f"{name}-patch", r, variant, method, qas, {})
        if p:
            d.update(p)
        out.append(d)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--qa", default="qa/test-enum.jsonl")
    a = ap.parse_args()
    qas = {json.loads(l)["qa_id"]: json.loads(l) for l in (ROOT / a.qa).open(encoding="utf-8")}
    old = {q["qa_id"]: q for q in (json.loads(l) for l in (ROOT / "qa/test.jsonl").open(encoding="utf-8")) if q["qtype"] == "enumerate"}
    mean = lambda x: sum(x) / len(x) if x else float("nan")  # noqa: E731

    def stat(rs, key, ids=None):
        vals = [mean([v[key] for k, v in r.items() if ids is None or k in ids]) for r in rs]
        return mean(vals)

    items = [len(q["answer"]["keys"]) for q in qas.values()]
    docs = [len(q["enum"]["docs"]) for q in qas.values()]
    print(f"# 「全部挙げる」の新しい問 ({len(qas)} 問、{a.name}-run1+run2 の平均)\n")
    print(f"項目の数: 中央値 {statistics.median(items)} (最小 {min(items)}・最大 {max(items)})。"
          f"根拠の文書の数: 中央値 {statistics.median(docs)} (最小 {min(docs)}・最大 {max(docs)})\n")
    for base in ("dirty", "clean"):
        print(f"## {'汚れあり' if base == 'dirty' else '汚れなし'}版\n")
        print("| 方法 | 正答 S | M | L | キーの再現率 S | M | L | 既存 15 問の正答 S | M | L |")
        print("|---|---|---|---|---|---|---|---|---|---|")
        for m in METHODS:
            acc, rec, oldacc = [], [], []
            for suf, _ in TIERS:
                rs = runs_of(a.name, base + suf, m, qas)
                acc.append(f"{100 * stat(rs, 'correct'):.1f}%" if rs else "入らない")
                rec.append(f"{stat(rs, 'key_recall'):.2f}" if rs else "-")
                ors = runs_of("scale", base + suf, m, old)
                oldacc.append(f"{100 * stat(ors, 'correct'):.1f}%" if ors else "入らない")
            print(f"| {NAMES[m]} | " + " | ".join(acc + rec + oldacc) + " |")
        print()
        print("根拠の再現率@5 (取った上位 5 件に、項目ごとの根拠がいくつ入ったか) と、挙げてはいけない値を挙げた問の数 (2 回の合計)\n")
        print("| 方法 | 根拠の再現率@5 S | M | L | 挙げてはいけない値 S | M | L |")
        print("|---|---|---|---|---|---|---|")
        for m in METHODS:
            rec, ext = [], []
            for suf, _ in TIERS:
                rs = runs_of(a.name, base + suf, m, qas)
                r5 = [v["recall"] for r in rs for v in r.values() if v["recall"] is not None]
                rec.append(f"{mean(r5):.2f}" if r5 else "-")
                ext.append(f"{sum(v['extra'] for r in rs for v in r.values())}/{sum(len(r) for r in rs)}" if rs else "-")
            print(f"| {NAMES[m]} | " + " | ".join(rec + ext) + " |")
        print()
    cats = defaultdict(set)
    for q in qas.values():
        cats[q["enum"]["category"]].add(q["qa_id"])
    for base in ("dirty", "clean"):
        print(f"## 種類ごとの正答 ({'汚れあり' if base == 'dirty' else '汚れなし'}版、S と L)\n")
        print("| 種類 | 問 | " + " | ".join(f"{NAMES[m]} S | L" for m in METHODS if m != "none") + " |")
        print("|---|---|" + "---|---|" * (len(METHODS) - 1))
        for c, ids in sorted(cats.items(), key=lambda x: -len(x[1])):
            row = []
            for m in METHODS:
                if m == "none":
                    continue
                for suf in ("", "_l"):
                    rs = runs_of(a.name, base + suf, m, qas)
                    row.append(f"{100 * stat(rs, 'correct', ids):.0f}%" if rs else "入らない")
            print(f"| {c} | {len(ids)} | " + " | ".join(row) + " |")
        print()

if __name__ == "__main__":
    main()
