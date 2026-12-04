"""Kimi が書いた「全部挙げる」質問 (qa/gen_enum/*.json) を機械的に検証して qa/test-enum.jsonl にまとめる (issue #4)。

落とすもの:
- Kimi が reject を返したもの
- 根拠の文字列 (quote) が汚れあり版の本文に一字一句ないもの
- キーの組の数が候補の項目の数と違うもの (集合が変わっている)
- 質問文に出てくる語のキー (そのキーだけ外す。外して項目の数が減れば落とす)
印を付けるもの (落とさない、人が見る):
- キーがどの文書にも出てこない (言い換えのキーなので、採点で落としやすい)
- 汚れなし版に根拠の文字列がない (候補の clean_quote があれば evidence_by_variant に入れる)

番号は Q1401 から候補の番号順に振る (v0.1.0 は Q1001〜Q1370)。
--merge で qa/test.jsonl の末尾に足す (同じ番号があれば置き換える)。

使い方: python3 bench/check_enum.py [--merge]
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from check_questions import corpus, norm

ROOT = Path(__file__).resolve().parent.parent
FIRST = 1401


# 候補を作ったときの 7 種類 (category_fine) を、どれも 5 問以上になる 4 種類にまとめる (issue #10)
CATEGORY = {
    "承認・条件": "承認・条件",
    "システム・手続き": "システム・手続き",
    "部署・窓口": "部署・拠点",
    "拠点・場所": "部署・拠点",
    "期限・金額": "期限・金額・改正・例外",
    "改正・経緯": "期限・金額・改正・例外",
    "例外・読み替え": "期限・金額・改正・例外",
}

def apply_edit(q, ed):
    """qa/enum-edits.json の直しを Kimi の出力に当てる (GPT の点検を受けて Claude が直した分)"""
    if not ed:
        return q
    q = json.loads(json.dumps(q))
    for k in ("question", "asker"):
        if k in ed:
            q[k] = ed[k]
    ans = q.setdefault("answer", {})
    drop = ed.get("drop_keys", [])
    if drop:
        idx = [i for i, alts in enumerate(ans.get("keys", [])) if any(d in alts for d in drop)]
        ans["keys"] = [alts for i, alts in enumerate(ans["keys"]) if i not in idx]
    for first, more in ed.get("add_alts", {}).items():
        ans["keys"] = [alts + [m for m in more if m not in alts] if alts[0] == first else alts for alts in ans["keys"]]
    for x in ed.get("add", []):
        ans.setdefault("keys", []).append(x["key"])
        q.setdefault("evidence", []).append({"doc_id": x["doc_id"], "quote": x["quote"]})
    if "text" in ed:
        ans["text"] = ed["text"]
    if "stale" in ed:
        ans["stale"] = ed["stale"]
    q["edited"] = ed.get("why", "")
    return q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", default="qa/enum-candidates.jsonl")
    ap.add_argument("--merge", action="store_true")
    a = ap.parse_args()
    out = ROOT / "qa/test-enum.jsonl"
    if a.merge:
        new = {json.loads(l)["qa_id"]: l for l in out.open(encoding="utf-8")}
        old = [l for l in (ROOT / "qa/test.jsonl").open(encoding="utf-8") if json.loads(l)["qa_id"] not in new]
        (ROOT / "qa/test.jsonl").write_text("".join(old) + "".join(new[k] for k in sorted(new)), encoding="utf-8")
        print(f"qa/test.jsonl: {len(old)} + {len(new)} 問")
        return

    dirty, clean = corpus("dirty"), corpus("clean")
    alltext = "".join(dirty.values()) + "".join(clean.values())
    cands = [json.loads(l) for l in (ROOT / a.cands).open(encoding="utf-8")]
    edits = json.loads((ROOT / "qa/enum-edits.json").read_text(encoding="utf-8")) if (ROOT / "qa/enum-edits.json").exists() else {}
    for c in cands:  # 足した項目は候補の項目にも足す (キーの組の数の照合と言い換えの対応のため)
        ed = edits.get(c["cid"], {})
        keep_items = [it for it in c["items"] if not any(it["key"][0] == k or k in it["key"] for k in ed.get("drop_keys", []))]
        c["items"] = keep_items + [{"key": x["key"], "doc_id": x["doc_id"], "quote": x["quote"]} for x in ed.get("add", [])]
    keep, rejected = [], []
    for n, c in enumerate(cands):
        p = ROOT / "qa/gen_enum" / f"{c['cid']}.json"
        if not p.exists():
            continue
        q = json.loads(p.read_text(encoding="utf-8"))
        reasons, flags = [], []
        ed = edits.get(c["cid"], {})
        if ed.get("drop"):
            reasons.append(f"点検で外した: {ed['drop']}")
        q = apply_edit(q, ed)
        if q.get("reject"):
            reasons.append(f"Kimi が見送り: {q['reject']}")
        qn = norm(q.get("question", ""))
        ev = q.get("evidence", [])
        bad = [e for e in ev if norm(e.get("quote", "")) not in dirty.get(e.get("doc_id"), "")]
        if bad or not ev:
            reasons.append(f"根拠が本文にない: {[e.get('quote', '')[:30] for e in bad] or '根拠なし'}")
        keys = q.get("answer", {}).get("keys", [])
        if len(keys) != len(c["items"]):
            reasons.append(f"キーの組の数が項目の数と違う: {len(keys)} / {len(c['items'])}")
        kept = []
        for i, alts in enumerate(keys):
            # 候補の項目の言い方 (文書から取った語) も言い換えの候補に足す。項目の数が同じときは順番どおりに対応する
            if len(keys) == len(c["items"]):
                alts = list(dict.fromkeys([*alts, *c["items"][i]["key"]]))
            ok = [x for x in alts if norm(x) not in qn]
            if ok:
                kept.append(ok)
            else:
                reasons.append(f"キーが質問文にある: {alts[0]}")
        for alts in kept:
            if not any(norm(x) in alltext for x in alts):
                flags.append(f"キーが文書にない: {alts[0]}")
        if q.get("edited"):
            flags.append(f"点検で直した: {q['edited']}")
        clean_ev, clean_ok = [], True
        for e in ev:
            if norm(e["quote"]) in clean.get(e["doc_id"], ""):
                clean_ev.append(e)
                continue
            alt = next((it.get("clean_quote") for it in c["items"] if it["quote"] == e["quote"] and it.get("clean_quote")), None)
            if alt and norm(alt) in clean.get(e["doc_id"], ""):
                clean_ev.append({"doc_id": e["doc_id"], "quote": alt})
            else:
                clean_ok = False
        rec = {"qa_id": f"Q{FIRST + n}", "split": "test", "question": q.get("question"), "asker": q.get("asker"),
               "as_of": q.get("as_of") or c["as_of"], "qtype": "enumerate", "position": q.get("position", "text"),
               "dirt": [], "ledger": [],
               "answer": {"keys": kept, "stale": q.get("answer", {}).get("stale", []), "text": q.get("answer", {}).get("text", "")},
               "evidence": ev, "origin": "kimi", "source_doc": ev[0]["doc_id"] if ev else None,
               "why_unique": q.get("why_unique", ""), "flags": flags,
               "enum": {"cid": c["cid"], "category": CATEGORY[c["category"]], "category_fine": c["category"],
                        "docs": sorted({e["doc_id"] for e in ev})}}
        if clean_ev != ev:
            flags.append("汚れなし版に根拠がない" if not clean_ok else "汚れなし版は根拠の文字列が違う")
            rec["evidence_by_variant"] = {"clean": clean_ev if clean_ok else None}
        (rejected if reasons else keep).append({**rec, "reject": reasons} if reasons else rec)
    with out.open("w", encoding="utf-8") as f:
        for r in keep:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (ROOT / "qa/rejected-enum.jsonl").open("w", encoding="utf-8") as f:
        for r in rejected:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"残した {len(keep)} / 落とした {len(rejected)}")
    print("落とした理由:", Counter(x.split(":")[0] for r in rejected for x in r["reject"]))
    print("印:", Counter(x.split(":")[0] for r in keep for x in r["flags"]))
    print("種類:", Counter(r["enum"]["category"] for r in keep))


if __name__ == "__main__":
    main()
