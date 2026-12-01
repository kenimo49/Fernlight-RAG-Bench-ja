"""採点: 検索 (根拠の文字列が取ったチャンクに含まれるか) と回答 (キーの文字列が回答に含まれるか)。

使い方: python3 bench/score.py results/pilot1/dirty [--qa qa/dev.jsonl]
規則で決めているので、言い換えた正解を落とすことがある。落としたものは --show で目で確かめる。
"""
import argparse
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 断りの言い方 (norm を通した形で比べる。norm は「ません」を「ない」にそろえる)
ABSTAIN = ["記載がない", "記載されていない", "記載はない", "分からない", "わからない", "見当たらない", "含まれていない",
           "確認できない", "提供されていない", "定められていない", "決まっていない", "定めはない", "規定はない", "規定されていない",
           "書かれていない", "情報がない", "情報はない"]


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("**", "").replace("〜", "~").replace("～", "~")
    # 丁寧形を普通形にそろえる (できます→できる、されません→されない、ありません→ない)
    for a, b in (("ございません", "ない"), ("ありません", "ない"), ("あります", "ある"), ("りません", "らない"), ("ります", "る"), ("ません", "ない"), ("ます", "る")):
        s = s.replace(a, b)
    s = re.sub(r"(\d),(?=\d{3})", r"\1", s)  # 20,800 → 20800
    s = re.sub(r"(\d+)万(\d*)円", lambda m: str(int(m.group(1)) * 10000 + int(m.group(2) or 0)) + "円", s)
    return re.sub(r"[\s|、]", "", s)


def has(text, alts):
    return any(norm(a) in text for a in alts)


def score_answer(qa, ans):
    a = norm(ans)
    if "keys" not in qa["answer"]:
        return {"correct": has(a, ABSTAIN), "stale": False, "abstained": has(a, ABSTAIN)}
    ok = all(has(a, alts) for alts in qa["answer"]["keys"])
    stale = (not ok) and any(has(a, alts) for alts in qa["answer"].get("stale", []))
    return {"correct": ok, "stale": stale, "abstained": has(a, ABSTAIN)}


def score_retrieval(qa, retrieved, variant="dirty"):
    ev_by = qa.get("evidence_by_variant", {})
    evidence = ev_by[variant] if variant in ev_by else qa["evidence"]
    if not evidence:
        return None
    texts = [norm(r["text"]) for r in retrieved]
    found = [any(norm(e["quote"]) in t for t in texts) for e in evidence]
    return {"recall": sum(found) / len(found), "all": all(found)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--qa", default="qa/dev.jsonl")
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    qas = {json.loads(l)["qa_id"]: json.loads(l) for l in (ROOT / a.qa).open(encoding="utf-8")}
    rows = []
    for f in sorted(Path(a.dir).glob("*.jsonl")):
        m = f.stem
        recs = [json.loads(l) for l in f.open(encoding="utf-8")]
        agg = defaultdict(list)
        for r in recs:
            if r["qa_id"] not in qas:
                continue
            qa = qas[r["qa_id"]]
            s = score_answer(qa, r.get("answer", ""))
            agg["correct"].append(s["correct"])
            agg["stale"].append(s["stale"])
            rt = score_retrieval(qa, r["retrieved"], Path(a.dir).name) if m not in ("none", "full") else None
            if rt:
                agg["recall"].append(rt["recall"])
                agg["all"].append(rt["all"])
            agg[f"type:{qa['qtype']}"].append(s["correct"])
            for d in qa["dirt"]:
                agg[f"dirt:{d}"].append(s["correct"])
            agg["wall"].append(r.get("wall_s", 0))
            agg["in"].append(r.get("in_tokens", 0))
            agg["usd"].append(r.get("usd_equiv") or 0)
            if a.show and not s["correct"]:
                print(f"[{m}] {r['qa_id']} {qa['question']}\n   → {r.get('answer', '')[:160]!r}")
        rows.append((m, agg))
    mean = lambda x: sum(x) / len(x) if x else float("nan")
    print("\n| 方法 | 正答 | 古い版で答えた | 根拠の再現率@5 | 根拠が全部そろう | 1問の秒数 | 1問の入力トークン | API換算$ (合計) |")
    print("|---|---|---|---|---|---|---|---|")
    for m, g in rows:
        rec = f"{mean(g['recall']):.2f}" if g["recall"] else "-"
        al = f"{mean(g['all']):.2f}" if g["all"] else "-"
        print(f"| {m} | {sum(g['correct'])}/{len(g['correct'])} | {sum(g['stale'])} | {rec} | {al} | "
              f"{mean(g['wall']):.1f} | {mean(g['in']):.0f} | {sum(g['usd']):.3f} |")
    keys = sorted({k for _, g in rows for k in g if k.startswith(("type:", "dirt:"))})
    print("\n| 区分 | " + " | ".join(m for m, _ in rows) + " |")
    print("|---|" + "---|" * len(rows))
    for k in keys:
        print(f"| {k} | " + " | ".join(f"{sum(g[k])}/{len(g[k])}" if g[k] else "-" for _, g in rows) + " |")


if __name__ == "__main__":
    main()
