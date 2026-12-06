"""run_local.py の結果で、外した問の理由と、問の組ごとの正答を数える (results/translate-test.md の「読み方」の数字)。

- 答えがある問で外したもののうち、根拠が上位 3 件にそろっていた問
- そのうち正解に数字がある問で、英訳したチャンクに数字が残っていたか (C の英訳は work/translate_cache.sqlite)
- 食い違い系の汚れ (VER/DUP/NEAR) がある問・ない問・計算がからむ問 (正解の説明に「割」「%」「×」) の正答
使い方: python3 bench/breakdown_tt.py results/tt-main/dirty --qa qa/test.jsonl
"""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score_tt  # noqa: E402,F401
from score import load_alts, score_answer, score_retrieval  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONFLICT = {"VER", "DUP", "NEAR"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--qa", default="qa/test.jsonl")
    a = ap.parse_args()
    qas = {json.loads(l)["qa_id"]: json.loads(l) for l in (ROOT / a.qa).open(encoding="utf-8")}
    rs = {arm: {json.loads(l)["qa_id"]: json.loads(l) for l in (Path(a.dir) / f"{arm}.jsonl").open(encoding="utf-8")}
          for arm in ("A1", "A2", "B", "C", "D")}
    alts = load_alts()
    db = sqlite3.connect(ROOT / "work" / "translate_cache.sqlite")
    en = lambda t: (db.execute("select v from t where k = ?", (hashlib.sha1(("en\x00" + t).encode()).hexdigest(),)).fetchone() or [""])[0]  # noqa: E731
    ans = [q for q in qas if "keys" in qas[q]["answer"]]
    ok = {arm: {q: score_answer(qas[q], rs[arm][q]["answer"])["correct"] for q in ans} for arm in rs}

    print("## 外した問の理由 (答えがある問)\n")
    print("| 構成 | 答えがある問 | 外した | うち根拠が上位3件にそろっていた | うち断った |")
    print("|---|---|---|---|---|")
    for arm in rs:
        fail = [q for q in ans if not ok[arm][q]]
        got = [q for q in fail if (score_retrieval(qas[q], rs[arm][q]["retrieved"], "dirty", alts) or {}).get("all")]
        abst = [q for q in fail if score_answer(qas[q], rs[arm][q]["answer"])["abstained"]]
        print(f"| {arm} | {len(ans)} | {len(fail)} | {len(got)} | {len(abst)} |")
        if arm == "C":
            kept = lost = 0
            for q in got:
                nums = [re.sub(r"\D", "", alts_[0]) for alts_ in qas[q]["answer"]["keys"] if re.search(r"\d", alts_[0])]
                if not nums:
                    continue
                text = re.sub(r"(\d),(\d)", r"\1\2", " ".join(en(r["text"]) for r in rs[arm][q]["retrieved"]))
                if all(n in text for n in nums):
                    kept += 1
                else:
                    lost += 1
            c_note = f"C: 根拠がそろっていたのに外した問のうち、正解に数字がある問で、英訳したチャンクに数字が残っていた {kept} 問・消えた {lost} 問"

    print(f"\n{c_note}\n\n## 問の組ごとの正答 (答えがある問)\n")
    groups = {
        "食い違い系の汚れあり (VER/DUP/NEAR)": [q for q in ans if CONFLICT & set(qas[q]["dirt"])],
        "食い違い系なし": [q for q in ans if not CONFLICT & set(qas[q]["dirt"])],
        "食い違い系なしの 1 か所 (single)": [q for q in ans if not CONFLICT & set(qas[q]["dirt"]) and qas[q]["qtype"] == "single"],
        "計算がからむ (正解の説明に「割」「%」「×」)": [q for q in ans if any(k in qas[q]["answer"].get("text", "") for k in ("割", "%", "％", "×"))],
    }
    print("| 問の組 | 問 | " + " | ".join(rs) + " |")
    print("|---|---|" + "---|" * len(rs))
    for g, qs in groups.items():
        print(f"| {g} | {len(qs)} | " + " | ".join(str(sum(ok[arm][q] for q in qs)) for arm in rs) + " |")


if __name__ == "__main__":
    main()
