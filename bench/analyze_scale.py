"""規模 S・M・L の比べ (issue #3)。results/<name>-run{1,2}/{dirty,clean}{,_m,_l}/<method>.jsonl を読む。

使い方: python3 bench/analyze_scale.py scale [--runs run1,run2]
強い NEAR (design/strong-near.tsv) の質問を除いた正答率も出す。M は D101〜D160 の行、L は全部の行の質問を除き、
S は同じ質問を除いた値と並べる (除き方を揃えないと、除いた質問の難しさの違いが差に混ざるため)
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze import load  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
METHODS = ["full", "hybrid", "bm25", "vector", "none"]
NAMES = {"full": "まるごと", "hybrid": "hybrid", "bm25": "BM25", "vector": "ベクトル", "none": "検索なし"}


def strong_near():
    m, l = set(), set()
    for line in (ROOT / "design" / "strong-near.tsv").open(encoding="utf-8"):
        if line.startswith("#") or line.startswith("doc_id") or not line.strip():
            continue
        doc, qs, _ = line.rstrip("\n").split("\t")
        s = set(qs.split(","))
        l |= s
        if int(doc[1:]) <= 160:
            m |= s
    return m, l


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--runs", default="run1,run2")
    ap.add_argument("--qa", default="qa/test.jsonl")
    a = ap.parse_args()
    qas = {json.loads(l)["qa_id"]: json.loads(l) for l in (ROOT / a.qa).open(encoding="utf-8")}
    runs = a.runs.split(",")
    sn_m, sn_l = strong_near()

    def cell(variant, method, drop=frozenset()):
        rs = [load(a.name, r, variant, method, qas, {}) for r in runs]
        rs = [r for r in rs if r]
        if not rs:
            return None
        accs = [sum(v["correct"] for k, v in r.items() if k not in drop) / sum(1 for k in r if k not in drop) for r in rs]
        return 100 * sum(accs) / len(accs)

    def tokens(variant, method):
        p = ROOT / "results" / f"{a.name}-{runs[0]}" / variant / f"{method}.jsonl"
        if not p.exists():
            return None
        rs = [json.loads(l) for l in p.open(encoding="utf-8")]
        return sum(r.get("in_tokens") or 0 for r in rs) / len(rs), sum(r.get("wall_s") or 0 for r in rs) / len(rs)

    f = lambda x: "入らない" if x is None else f"{x:.1f}%"  # noqa: E731
    print(f"# 規模 S・M・L の正答率 ({a.name}, {'+'.join(runs)} の平均)\n")
    print(f"強い NEAR: M {len(sn_m)} 問、L {len(sn_l)} 問 (design/strong-near.tsv)\n")
    for base in ("dirty", "clean"):
        print(f"## {'汚れあり' if base == 'dirty' else '汚れなし'}版\n")
        print("| 方法 | S | M | L | S (M の強NEARを除く) | M (強NEARを除く) | S (L の強NEARを除く) | L (強NEARを除く) |")
        print("|---|---|---|---|---|---|---|---|")
        for m in METHODS:
            s, mm, l = cell(base, m), cell(base + "_m", m), cell(base + "_l", m)
            print(f"| {NAMES[m]} | {f(s)} | {f(mm)} | {f(l)} | {f(cell(base, m, sn_m))} | {f(cell(base + '_m', m, sn_m))} "
                  f"| {f(cell(base, m, sn_l))} | {f(cell(base + '_l', m, sn_l))} |")
        print()
    print("## 1 問あたりの入力トークンと秒 (汚れあり版、1 回目)\n")
    print("| 方法 | S | M | L |\n|---|---|---|---|")
    for m in METHODS:
        row = []
        for v in ("dirty", "dirty_m", "dirty_l"):
            t = tokens(v, m)
            row.append("入らない" if t is None else f"{t[0]:,.0f} tok / {t[1]:.1f} 秒")
        print(f"| {NAMES[m]} | " + " | ".join(row) + " |")


if __name__ == "__main__":
    main()
