"""事前登録 (PREREGISTRATION.md) どおりに、本番の測定の結果をまとめる。

使い方: python3 bench/analyze.py measure1 [--qa qa/test.jsonl] > results/measure1.md
results/<name>-run1/{dirty,clean}/<method>.jsonl と -run2 を読む。
"""
import argparse
import json
import random
from math import comb
from pathlib import Path

from score import load_alts, score_answer, score_retrieval

ROOT = Path(__file__).resolve().parent.parent
METHODS = ["bm25", "vector", "hybrid", "full"]
CELLS_DIRT = ["ALIAS", "VER", "TABLE", "NEAR", "RENAME"]


def load(name, run, variant, method, qas, alts=None):
    p = ROOT / "results" / f"{name}-{run}" / variant / f"{method}.jsonl"
    if not p.exists():
        return None
    out = {}
    for l in p.open(encoding="utf-8"):
        r = json.loads(l)
        if r["qa_id"] not in qas:
            continue
        q = qas[r["qa_id"]]
        s = score_answer(q, r.get("answer", ""))
        rt = score_retrieval(q, r["retrieved"], variant, alts) if method not in ("none", "full") else None
        out[r["qa_id"]] = {**s, "recall": rt["recall"] if rt else None, "usd": r.get("usd_equiv") or 0, "wall": r.get("wall_s", 0)}
    return out


def boot_diff(a, b, n=10000, seed=0):
    """対にした差 (b - a) の平均と 95% 区間。a, b は質問ごとの 0/1 または 0..1"""
    rnd = random.Random(seed)
    k = len(a)
    d = [y - x for x, y in zip(a, b)]
    mean = sum(d) / k
    ms = sorted(sum(d[rnd.randrange(k)] for _ in range(k)) / k for _ in range(n))
    return mean, ms[int(0.025 * n)], ms[int(0.975 * n)]


def mcnemar(a, b):
    """正誤の対の検定 (正確な二項検定)。a だけ正解 n10、b だけ正解 n01"""
    n10 = sum(1 for x, y in zip(a, b) if x and not y)
    n01 = sum(1 for x, y in zip(a, b) if y and not x)
    n = n10 + n01
    if n == 0:
        return n10, n01, 1.0
    k = min(n10, n01)
    p = min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)
    return n10, n01, p


def pct(x):
    return f"{100 * x:.1f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--qa", default="qa/test.jsonl")
    ap.add_argument("--no-alt", action="store_true", help="代わりの根拠を使わない (v0.1.0 の採点)")
    a = ap.parse_args()
    alts = {} if a.no_alt else load_alts()
    qas = {json.loads(l)["qa_id"]: json.loads(l) for l in (ROOT / a.qa).open(encoding="utf-8")}
    ids = sorted(qas)
    R = {}
    for run in ("run1", "run2"):
        for v in ("dirty", "clean"):
            for m in METHODS + ["none"]:
                d = load(a.name, run, v, m, qas, alts)
                if d:
                    R[(run, v, m)] = d
    if R:  # 測定のあとに足した問 (issue #4 の Q1401〜) は、回答のある測定だけで数える
        ids = sorted(set(qas).intersection(*(set(d) for d in R.values())))

    def corr(v, m, mode, sub=ids):
        r1, r2 = R.get(("run1", v, m)), R.get(("run2", v, m))
        rs = [r for r in (r1, r2) if r]
        if not rs:
            return None
        if mode == "both":
            return [1.0 if all(r[i]["correct"] for r in rs) else 0.0 for i in sub]
        return [sum(r[i]["correct"] for r in rs) / len(rs) for i in sub]

    print(f"# 本番の測定 {a.name} の結果\n\n質問 {len(ids)} 問。回数: " +
          ", ".join(sorted({k[0] for k in R})) + "。事前登録は PREREGISTRATION.md\n")

    # 検索なしで正解できた質問
    none = [R[k] for k in R if k[1] == "dirty" and k[2] == "none"]
    no_rag = {i for i in ids if none and any(r[i]["correct"] for r in none)}
    print(f"検索なしで正解できた質問: {len(no_rag)} 問 (下の表は全問。除いた版は最後)\n")

    print("## 主な結果: 汚れなし → 汚れあり の正答率\n")
    print("| 方法 | 汚れなし | 汚れあり | 差 (2回とも正解) | 95% 区間 | 汚れなしだけ正解 / 汚れありだけ正解 | McNemar p | 差 (2回の平均) |")
    print("|---|---|---|---|---|---|---|---|")
    for m in METHODS:
        c, d = corr("clean", m, "both"), corr("dirty", m, "both")
        if c is None or d is None:
            continue
        mean, lo, hi = boot_diff(c, d)
        n10, n01, p = mcnemar(c, d)
        cm, dm = corr("clean", m, "mean"), corr("dirty", m, "mean")
        mm, mlo, mhi = boot_diff(cm, dm)
        print(f"| {m} | {pct(sum(c) / len(c))} | {pct(sum(d) / len(d))} | {100 * mean:+.1f} | [{100 * lo:+.1f}, {100 * hi:+.1f}] | {n10} / {n01} | {p:.3g} | {100 * mm:+.1f} [{100 * mlo:+.1f}, {100 * mhi:+.1f}] |")
    if none:
        nn = corr("dirty", "none", "both")
        print(f"| none (検索なし) | - | {pct(sum(nn) / len(nn))} | | | | | |")

    def table(title, key_of):
        groups = {}
        for i in ids:
            for k in key_of(qas[i]):
                groups.setdefault(k, []).append(i)
        print(f"\n## {title}\n")
        print("| 区分 | 問 | " + " | ".join(f"{m} なし→あり" for m in METHODS) + " |")
        print("|---|---|" + "---|" * len(METHODS))
        for k in sorted(groups):
            sub = groups[k]
            cells = []
            for m in METHODS:
                c, d = corr("clean", m, "both", sub), corr("dirty", m, "both", sub)
                cells.append(f"{pct(sum(c) / len(c))}→{pct(sum(d) / len(d))}" if c and d else "-")
            print(f"| {k} | {len(sub)} | " + " | ".join(cells) + " |")

    table("質問の型ごと (2回とも正解)", lambda q: [q["qtype"]])
    table("汚れの種類ごと (事前に決めたマス、2回とも正解)", lambda q: [d for d in q["dirt"] if d in CELLS_DIRT])

    print("\n## 根拠の再現率@5 (両方の版に根拠の文字列がある質問、run1)\n")
    print("| 方法 | 問 | 汚れなし | 汚れあり |")
    print("|---|---|---|---|")
    for m in ["bm25", "vector", "hybrid"]:
        c, d = R.get(("run1", "clean", m)), R.get(("run1", "dirty", m))
        if not (c and d):
            continue
        sub = [i for i in ids if c[i]["recall"] is not None and d[i]["recall"] is not None]
        print(f"| {m} | {len(sub)} | {sum(c[i]['recall'] for i in sub) / len(sub):.3f} | {sum(d[i]['recall'] for i in sub) / len(sub):.3f} |")

    print("\n## 古い版で答えた割合・断り (run1)\n")
    print("| 方法 | 版 | 古い版で答えた | 答えがない質問で断れた | 答えがある質問で誤って断った |")
    print("|---|---|---|---|---|")
    unans = [i for i in ids if qas[i]["qtype"] == "unanswerable"]
    ans = [i for i in ids if qas[i]["qtype"] != "unanswerable"]
    for m in METHODS:
        for v in ("clean", "dirty"):
            r = R.get(("run1", v, m))
            if not r:
                continue
            st = sum(r[i]["stale"] for i in ids)
            ok = sum(r[i]["correct"] for i in unans)
            fa = sum(r[i]["abstained"] for i in ans)
            print(f"| {m} | {v} | {st} | {ok}/{len(unans)} | {fa}/{len(ans)} |")

    if no_rag:
        sub = [i for i in ids if i not in no_rag]
        print(f"\n## 検索なしで正解できた {len(no_rag)} 問を除いた正答率 (2回とも正解、{len(sub)} 問)\n")
        print("| 方法 | 汚れなし | 汚れあり |")
        print("|---|---|---|")
        for m in METHODS:
            c, d = corr("clean", m, "both", sub), corr("dirty", m, "both", sub)
            if c and d:
                print(f"| {m} | {pct(sum(c) / len(c))} | {pct(sum(d) / len(d))} |")

    print("\n## 費用と時間 (API 換算、全回の合計)\n")
    print("| 方法 | 回数 | API換算$ | 1問の秒数 |")
    print("|---|---|---|---|")
    for m in METHODS + ["none"]:
        rs = [R[k] for k in R if k[2] == m]
        if rs:
            n = sum(len(r) for r in rs)
            print(f"| {m} | {n} | {sum(x['usd'] for r in rs for x in r.values()):.2f} | {sum(x['wall'] for r in rs for x in r.values()) / n:.1f} |")


if __name__ == "__main__":
    main()
