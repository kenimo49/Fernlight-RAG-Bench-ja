"""事前登録 2 どおりに、汚れを 1 種類ずつ入れた版の結果をまとめる。

比べる相手は測定 1 の汚れなし版・汚れあり版の run1 (1 種類ずつの版も 1 回なので、回数をそろえる)。
使い方: python3 bench/analyze_ablation.py > results/measure2.md
"""
import json
from pathlib import Path

from analyze import boot_diff, mcnemar, pct
from score import score_answer

ROOT = Path(__file__).resolve().parent.parent
METHODS = ["bm25", "vector", "hybrid"]
KINDS = {"rename": "RENAME", "alias": "ALIAS", "ver": "VER", "table": "TABLE", "dup": "DUP"}


def correct(path, qas):
    if not path.exists():
        return None
    out = {}
    for l in path.open(encoding="utf-8"):
        r = json.loads(l)
        if r["qa_id"] in qas:
            out[r["qa_id"]] = 1.0 if score_answer(qas[r["qa_id"]], r.get("answer", ""))["correct"] else 0.0
    return out


def main():
    qas = {json.loads(l)["qa_id"]: json.loads(l) for l in (ROOT / "qa/test.jsonl").open(encoding="utf-8")}
    base = {(v, m): correct(ROOT / f"results/measure1-run1/{v}/{m}.jsonl", qas) for v in ("clean", "dirty") for m in METHODS}
    ids = sorted(set(qas) & set(base[("dirty", METHODS[0])]))  # 測定のあとに足した問 (issue #4) は数えない
    abl = {(k, m): correct(ROOT / f"results/measure2-run1/{k}/{m}.jsonl", qas) for k in KINDS for m in METHODS}

    print("# 測定 2: 汚れを 1 種類ずつ入れた版\n\n事前登録は PREREGISTRATION.md の「事前登録 2」。比べる相手は測定 1 の run1。1 回ずつ。\n")
    print("## 全問 (367 問) の正答率\n")
    print("| 版 | " + " | ".join(METHODS) + " |")
    print("|---|" + "---|" * len(METHODS))
    for name, key in [("汚れなし", "clean")] + [(k, k) for k in KINDS] + [("汚れあり (全部)", "dirty")]:
        cells = []
        for m in METHODS:
            d = base.get((key, m)) if key in ("clean", "dirty") else abl.get((key, m))
            cells.append(pct(sum(d[i] for i in ids) / len(ids)) if d else "-")
        print(f"| {name} | " + " | ".join(cells) + " |")

    print("\n## 汚れなし版との差 (全問、対のブートストラップ 95% 区間、McNemar p)\n")
    print("| 版 | " + " | ".join(METHODS) + " |")
    print("|---|" + "---|" * len(METHODS))
    sums = {m: 0.0 for m in METHODS}
    for k in KINDS:
        cells = []
        for m in METHODS:
            c, d = base[("clean", m)], abl.get((k, m))
            if not d:
                cells.append("-")
                continue
            a, b = [c[i] for i in ids], [d[i] for i in ids]
            mean, lo, hi = boot_diff(a, b)
            _, _, p = mcnemar(a, b)
            sums[m] += mean
            cells.append(f"{100 * mean:+.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}] p={p:.2g}")
        print(f"| {k} | " + " | ".join(cells) + " |")
    print("| 5 つの差の合計 | " + " | ".join(f"{100 * sums[m]:+.1f}" for m in METHODS) + " |")
    cells = []
    for m in METHODS:
        c, d = base[("clean", m)], base[("dirty", m)]
        cells.append(f"{100 * (sum(d[i] for i in ids) - sum(c[i] for i in ids)) / len(ids):+.1f}")
    print("| 汚れあり (全部) | " + " | ".join(cells) + " |")

    print("\n## その汚れの質問に限った正答率 (汚れなし → その汚れだけ → 汚れあり)\n")
    print("| 版 | 問 | " + " | ".join(METHODS) + " |")
    print("|---|---|" + "---|" * len(METHODS))
    for k, tag in KINDS.items():
        sub = [i for i in ids if tag in qas[i]["dirt"]]
        if not sub:
            continue
        cells = []
        for m in METHODS:
            c, d, a = base[("clean", m)], abl.get((k, m)), base[("dirty", m)]
            f = lambda x: pct(sum(x[i] for i in sub) / len(sub)) if x else "-"
            cells.append(f"{f(c)} → {f(d)} → {f(a)}")
        print(f"| {k} | {len(sub)} | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
