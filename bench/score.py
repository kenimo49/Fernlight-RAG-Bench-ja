"""採点: 検索 (根拠の文字列が取ったチャンクに含まれるか) と回答 (キーの文字列が回答に含まれるか)。

使い方: python3 bench/score.py results/pilot1/dirty [--qa qa/dev.jsonl] [--no-alt]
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
           "書かれていない", "情報がない", "情報はない", "設定されていない", "決定されていない", "明記されていない",
           "明記がない", "未定", "まだ実装されていない"]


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
        ok = has(a, ABSTAIN + qa["answer"].get("abstain_alts", []))  # abstain_alts: その質問に限った断り方
        return {"correct": ok, "stale": False, "abstained": has(a, ABSTAIN)}
    hit = [has(a, alts) for alts in qa["answer"]["keys"]]
    ok = all(hit)
    stale = (not ok) and any(has(a, alts) for alts in qa["answer"].get("stale", []))
    # key_recall: キーのうち回答に含まれた割合 (enumerate で一部だけ挙げた回答を見る。issue #4)
    # extra: 挙げてはいけない値 (stale) を挙げたか。enumerate では正解でも数える (適合率の代わり)
    # 正解のキーの部分にある語は数えない (「総務部」が「人事総務部」に含まれるなど)
    rest = a
    for alts in qa["answer"]["keys"]:
        for x in sorted((norm(x) for x in alts), key=len, reverse=True):
            rest = rest.replace(x, "")
    extra = any(has(rest, alts) for alts in qa["answer"].get("stale", []))
    return {"correct": ok, "stale": stale, "abstained": has(a, ABSTAIN), "key_recall": sum(hit) / len(hit), "extra": extra}


_TEXT = {}


def variant_text(variant):
    if variant not in _TEXT:
        p = ROOT / "work" / variant / "extracted.jsonl"
        _TEXT[variant] = {json.loads(l)["doc_id"]: norm(json.loads(l)["text"]) for l in p.open(encoding="utf-8")} if p.exists() else None
    return _TEXT[variant]


def load_alts(path=ROOT / "qa" / "test-alt-evidence.jsonl"):
    """根拠の代わりになる別の箇所 (issue #2)。{qa_id: {元の根拠の quote: [(代わりの quote, 確かめた版), ...]}}"""
    alts = defaultdict(lambda: defaultdict(list))
    if path.exists():
        for l in path.open(encoding="utf-8"):
            r = json.loads(l)
            for a in r["alts"]:
                alts[r["qa_id"]][a["ev_quote"]].append((a["quote"], a["variants"]))
    return alts


def score_retrieval(qa, retrieved, variant="dirty", alts=None):
    """根拠ごとに、元の quote か代わりの quote (alts) のどれかが取ったチャンクにあれば取れたとする。
    汚れあり版・汚れなし版では、その版で確かめた代わりだけを使う。
    規模の段の版 (dirty_m など) は、元の版 (dirty) と同じ根拠で採点する (根拠は S の 74 本の中にあり、足した文書にはない)"""
    text_variant = variant
    variant = variant.split("_")[0]
    ev_by = qa.get("evidence_by_variant", {})
    if variant in ev_by:
        evidence = ev_by[variant]
    elif variant in ("dirty", "clean"):
        evidence = qa["evidence"]
    else:
        # 1 種類ずつ入れた版: 汚れなし版の根拠か汚れあり版の根拠のうち、この版の本文に全部あるほうを使う
        text = variant_text(text_variant) or {}
        evidence = None
        for cand in (ev_by.get("clean", qa["evidence"]), qa["evidence"]):
            if cand and all(norm(e["quote"]) in text.get(e["doc_id"], "") for e in cand):
                evidence = cand
                break
    if not evidence:
        return None
    texts = [norm(r["text"]) for r in retrieved]
    alt = (alts or {}).get(qa["qa_id"], {})
    ok = lambda vs: variant in vs or variant not in ("dirty", "clean")  # noqa: E731
    found = [any(norm(q) in t for q in [e["quote"], *(a for a, vs in alt.get(e["quote"], []) if ok(vs))] for t in texts)
             for e in evidence]
    return {"recall": sum(found) / len(found), "all": all(found)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--qa", default="qa/dev.jsonl")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--no-alt", action="store_true", help="代わりの根拠を使わない (v0.1.0 の採点)")
    a = ap.parse_args()
    alts = {} if a.no_alt else load_alts()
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
            rt = score_retrieval(qa, r["retrieved"], Path(a.dir).name, alts) if m not in ("none", "full") else None
            if rt:
                agg["recall"].append(rt["recall"])
                agg["all"].append(rt["all"])
            agg[f"type:{qa['qtype']}"].append(s["correct"])
            if qa["qtype"] == "enumerate":
                agg["enum_recall"].append(s.get("key_recall", float(s["correct"])))
                agg["enum_extra"].append(s.get("extra", False))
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
    if any(g["enum_recall"] for _, g in rows):
        print("\n| enumerate | " + " | ".join(m for m, _ in rows) + " |")
        print("|---|" + "---|" * len(rows))
        print("| キーの再現率 | " + " | ".join(f"{mean(g['enum_recall']):.2f}" for _, g in rows) + " |")
        print("| 挙げてはいけない値を挙げた | " + " | ".join(f"{sum(g['enum_extra'])}/{len(g['enum_extra'])}" for _, g in rows) + " |")
    keys = sorted({k for _, g in rows for k in g if k.startswith(("type:", "dirt:"))})
    print("\n| 区分 | " + " | ".join(m for m, _ in rows) + " |")
    print("|---|" + "---|" * len(rows))
    for k in keys:
        print(f"| {k} | " + " | ".join(f"{sum(g[k])}/{len(g[k])}" if g[k] else "-" for _, g in rows) + " |")


if __name__ == "__main__":
    main()
