"""run_local.py の結果の集計。規則の採点 (score_tt) と判定役 (judge_tt) の正答率、質問の型・汚れごとの正答率、
対になる構成どうしの差 (McNemar の正確検定) を出す。

翻訳の効き目は、答えるモデルを固定した A1 (Qwen3-0.6B に日本語のまま) → D (同じモデルに英訳して) で見る。
LSLM-1 の効き目は B → C (日本語のまま → 英訳して)。

使い方: python3 bench/analyze_tt.py results/tt-main/dirty --qa qa/test.jsonl [--ref results/measure1-run1/dirty/bm25.jsonl]
"""
import argparse
import json
import sys
from collections import defaultdict
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_tt  # noqa: E402,F401  (断りの言い方を足す)
from score import score_answer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ARMS = ["A1", "A2", "B", "C", "D"]
PAIRS = [("B", "C", "LSLM-1 に英訳して渡す"), ("A1", "D", "Qwen3-0.6B に英訳して渡す"),
         ("A1", "C", "Qwen3-0.6B (日本語) vs 翻訳+LSLM-1"), ("A2", "C", "Qwen3-1.7B (日本語) vs 翻訳+LSLM-1")]


def mcnemar(a, b):
    """a, b: 同じ問の正誤の列。片方だけ正解の数 (b_only, a_only) と両側の正確な p"""
    ao = sum(x and not y for x, y in zip(a, b))
    bo = sum(y and not x for x, y in zip(a, b))
    n = ao + bo
    if n == 0:
        return ao, bo, 1.0
    p = sum(comb(n, i) for i in range(0, min(ao, bo) + 1)) / 2 ** n * 2
    return ao, bo, min(p, 1.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--qa", default="qa/test.jsonl")
    ap.add_argument("--ref", default="results/measure1-run1/dirty/bm25.jsonl")
    a = ap.parse_args()
    d = Path(a.dir)
    qas = {json.loads(l)["qa_id"]: json.loads(l) for l in (ROOT / a.qa).open(encoding="utf-8")}
    ids = list(qas)

    rule, recs = {}, {}
    for arm in ARMS:
        rs = {json.loads(l)["qa_id"]: json.loads(l) for l in (d / f"{arm}.jsonl").open(encoding="utf-8")}
        recs[arm] = rs
        rule[arm] = {q: score_answer(qas[q], rs[q]["answer"])["correct"] for q in ids}
    ref_path = ROOT / a.ref
    ref = {}
    if ref_path.exists():
        rr = {json.loads(l)["qa_id"]: json.loads(l) for l in ref_path.open(encoding="utf-8")}
        ref = {q: score_answer(qas[q], rr[q]["answer"])["correct"] for q in ids if q in rr}
    judge = defaultdict(dict)
    for arm in ARMS:
        p = d / "judge" / f"{arm}.jsonl"
        if p.exists():
            for l in p.open(encoding="utf-8"):
                r = json.loads(l)
                judge[(arm, r["field"])][r["qa_id"]] = r["verdict"] == "correct"

    pct = lambda xs: f"{100 * sum(xs) / len(xs):.1f}% ({sum(xs)}/{len(xs)})" if xs else "-"  # noqa: E731
    print("## 正答率 (全問)\n")
    print("| 構成 | 規則の採点 | 判定役 (和訳した回答) | 判定役 (英語の回答) | 1問の秒数 (GPU) | 1問の入力トークン |")
    print("|---|---|---|---|---|---|")
    for arm in ARMS:
        j = [judge[(arm, "answer")][q] for q in ids if q in judge[(arm, "answer")]]
        je = [judge[(arm, "answer_en")][q] for q in ids if q in judge[(arm, "answer_en")]]
        w = [recs[arm][q]["wall_s"] for q in ids]
        t = [recs[arm][q]["in_tokens"] for q in ids]
        print(f"| {arm} | {pct([rule[arm][q] for q in ids])} | {pct(j)} | {pct(je)} | {sum(w) / len(w):.2f} | {sum(t) / len(t):.0f} |")
    if ref:
        print(f"| 参考: Haiku (上位5件、{len(ref)}問) | {pct(list(ref.values()))} | | | | |")

    print("\n## 質問の型・汚れごと (規則の採点)\n")
    groups = defaultdict(list)
    for q in ids:
        groups[f"type:{qas[q]['qtype']}"].append(q)
        for x in qas[q]["dirt"]:
            groups[f"dirt:{x}"].append(q)
    print("| 区分 | 問 | " + " | ".join(ARMS) + " | A1→D | B→C |")
    print("|---|---|" + "---|" * (len(ARMS) + 2))
    for k in sorted(groups):
        qs = groups[k]
        cells = [f"{sum(rule[arm][q] for q in qs)}" for arm in ARMS]
        dd = sum(rule["D"][q] for q in qs) - sum(rule["A1"][q] for q in qs)
        bc = sum(rule["C"][q] for q in qs) - sum(rule["B"][q] for q in qs)
        print(f"| {k} | {len(qs)} | " + " | ".join(cells) + f" | {dd:+d} | {bc:+d} |")

    print("\n## 対の比較 (規則の採点、McNemar 正確検定)\n")
    print("| 比較 | 前だけ正解 | 後だけ正解 | p |")
    print("|---|---|---|---|")
    for x, y, label in PAIRS:
        ao, bo, p = mcnemar([rule[x][q] for q in ids], [rule[y][q] for q in ids])
        print(f"| {x}→{y} ({label}) | {ao} | {bo} | {p:.3g} |")
    if judge[("C", "answer")] and judge[("C", "answer_en")]:
        print("\n## 和訳で落ちた分 (判定役: 英語では正解、和訳では不正解)\n")
        for arm in ("C", "D"):
            ja, en = judge[(arm, "answer")], judge[(arm, "answer_en")]
            lost = [q for q in ids if en.get(q) and not ja.get(q)]
            gain = [q for q in ids if ja.get(q) and not en.get(q)]
            print(f"- {arm}: 英語で正解→和訳で不正解 {len(lost)} 問、逆 {len(gain)} 問")


if __name__ == "__main__":
    main()
