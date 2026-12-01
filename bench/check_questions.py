"""Kimi が作った質問 (qa/gen/*.json) を機械的に検証して qa/test.jsonl にまとめる。

落とすもの:
- 根拠の文字列 (quote) が汚れあり版の本文に一字一句ないもの
- 正解のキーがすべて質問文に含まれる語だったもの (質問をなぞるだけで正解になる)
印を付けるもの (落とさない、人が見る):
- 汚れなし版に根拠の文字列がない (evidence_by_variant が要る)
- 正解のキーがどの文書にも出てこない (言い換えのキーなので、採点で落としやすい)

使い方: python3 bench/check_questions.py
"""
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def norm(s):
    s = unicodedata.normalize("NFKC", s)
    s = re.sub(r"(\d),(?=\d{3})", r"\1", s)
    return re.sub(r"[\s|、]", "", s)


def corpus(variant):
    return {json.loads(l)["doc_id"]: norm(json.loads(l)["text"])
            for l in (ROOT / "work" / variant / "extracted.jsonl").open(encoding="utf-8")}


def main():
    dirty, clean = corpus("dirty"), corpus("clean")
    alltext = "".join(dirty.values()) + "".join(clean.values())
    keep, rejected = [], []
    n = 1000
    for p in sorted((ROOT / "qa/gen").glob("D*.json")):
        g = json.loads(p.read_text(encoding="utf-8"))
        for q in g.get("questions", []):
            reasons, flags = [], []
            qn = norm(q.get("question", ""))
            ev = q.get("evidence", [])
            if q.get("qtype") != "unanswerable":
                bad = [e for e in ev if norm(e.get("quote", "")) not in dirty.get(e.get("doc_id"), "")]
                if bad or not ev:
                    reasons.append(f"根拠が本文にない: {[e.get('quote', '')[:30] for e in bad] or '根拠なし'}")
                keys = q.get("answer", {}).get("keys", [])
                kept = [alts for alts in keys if not any(norm(a) in qn for a in alts)]
                if keys and not kept:
                    reasons.append("キーがすべて質問文にある")
                q.setdefault("answer", {})["keys"] = kept
                if not kept:
                    reasons.append("キーがない") if "キーがすべて質問文にある" not in reasons else None
                for alts in kept:
                    if not any(norm(a) in alltext for a in alts):
                        flags.append(f"キーが文書にない: {alts[0]}")
                if any(norm(e.get("quote", "")) not in clean.get(e.get("doc_id"), "") for e in ev):
                    flags.append("汚れなし版に根拠がない")
            n += 1
            rec = {"qa_id": f"Q{n:04d}", "split": "test", "question": q.get("question"), "asker": q.get("asker"),
                   "as_of": q.get("as_of") or "2025-11-15", "qtype": q.get("qtype"), "position": q.get("position"),
                   "dirt": q.get("dirt", []), "ledger": q.get("ledger", []),
                   "answer": ({"unanswerable_kind": q["answer"].get("unanswerable_kind", "near_topic")}
                              if q.get("qtype") == "unanswerable" else
                              {"keys": q["answer"]["keys"], "stale": q["answer"].get("stale", []), "text": q["answer"].get("text", "")}),
                   "evidence": ev, "origin": "kimi", "source_doc": g["_meta"]["doc_id"],
                   "why_unique": q.get("why_unique", ""), "flags": flags}
            if "汚れなし版に根拠がない" in flags:
                # 汚れなし版では根拠の文字列が変わっている。検索の採点はこの版では行わない (回答の採点はする)
                rec["evidence_by_variant"] = {"clean": None}
            (rejected if reasons else keep).append({**rec, "reject": reasons} if reasons else rec)
    with (ROOT / "qa/test.jsonl").open("w", encoding="utf-8") as f:
        for r in keep:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (ROOT / "qa/rejected.jsonl").open("w", encoding="utf-8") as f:
        for r in rejected:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"残した {len(keep)} / 落とした {len(rejected)}")
    print("落とした理由:", Counter(x.split(":")[0] for r in rejected for x in r["reject"]))
    print("印:", Counter(x.split(":")[0] for r in keep for x in r["flags"]))
    print("型:", Counter(r["qtype"] for r in keep))
    print("汚れ:", Counter(d for r in keep for d in r["dirt"]).most_common())
    print("asker あり:", sum(1 for r in keep if r["asker"]), " 元の文書の数:", len({r["source_doc"] for r in keep}))


if __name__ == "__main__":
    main()
