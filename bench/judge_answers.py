"""質問・用意した正解・各モデルの回答を、Claude と Kimi 以外の系統 (GPT) に判定させる (issue #1)。

判定の対象:
- どれかのモデルの回答が、規則の採点 (bench/score.py) で正解と食い違った質問
- --extra に挙げた質問 (v0.1.0 で Claude Opus が「キーが狭いだけ」とした質問など、判定し直したいもの)
- --sample: 全モデルが正解と一致した質問から無作為に N 問 (「回答と正解が同じように誤っている」をどれだけ見落としているかの見積もり)

指示は bench/judge/prompt.md、モデル ID と単価は bench/judge/config.json に固定する。
全文書を system の先頭に毎回同じ並びで置くので、2 問目からキャッシュが効く。

使い方:
  python3 bench/judge_answers.py dirty judge_gpt \
    --answers haiku-1=results/measure1-run1/dirty/full.jsonl,haiku-2=results/measure1-run2/dirty/full.jsonl,kimi=results/check_kimi/dirty/full.jsonl \
    [--extra Q1005,Q1020] [--sample 30] [--limit 1] [--dry] [--config config_kimi.json]

#1 で使った --extra は bench/judge/extra_<variant>.txt (v0.1.0 で Claude Opus が「キーが狭いだけ」とした問)。
  --extra "$(paste -sd, bench/judge/extra_dirty.txt)" --sample 30 で、results/judge_gpt/ と同じ問の組になる
"""
import argparse
import json
import os
import random
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import PERSONAS, load_docs  # noqa: E402
from score import score_answer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
JUDGE = ROOT / "bench" / "judge"


def load_answers(spec):
    out = {}
    for item in spec.split(","):
        name, path = item.split("=", 1)
        out[name] = {json.loads(l)["qa_id"]: json.loads(l).get("answer", "") for l in (ROOT / path).open(encoding="utf-8")}
    return out


def gold_block(qa):
    a = qa["answer"]
    if qa["qtype"] == "unanswerable":
        g = "文書からは答えが決まらない (「資料に記載がない」と断るのが正解)"
    else:
        g = (f"{a.get('text', '')}\n必ず含むべき語 (各組のどれか): {json.dumps(a.get('keys', []), ensure_ascii=False)}\n"
             f"古い版などの誤りの値: {json.dumps(a.get('stale', []), ensure_ascii=False)}")
    ev = "\n".join(f"- {e['doc_id']}: {e['quote']}" for e in qa.get("evidence", []))
    return f"{g}\n根拠として挙げた箇所:\n{ev or '(なし)'}\n正解が 1 つに決まる理由 (作成時のメモ): {qa.get('why_unique', '')}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variant")
    ap.add_argument("run")
    ap.add_argument("--answers", required=True)
    ap.add_argument("--qa", default="qa/test.jsonl")
    ap.add_argument("--extra", default="")
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--config", default="config.json", help="bench/judge/ の設定ファイル (2 人目の判定役は config_kimi.json)")
    a = ap.parse_args()

    cfg = json.loads((JUDGE / a.config).read_text(encoding="utf-8"))
    qas = {json.loads(l)["qa_id"]: json.loads(l) for l in (ROOT / a.qa).open(encoding="utf-8")}
    answers = load_answers(a.answers)

    reason = {}
    for qid, qa in qas.items():
        miss = [m for m, ans in answers.items() if qid in ans and not score_answer(qa, ans[qid])["correct"]]
        if miss:
            reason[qid] = "食い違い: " + ",".join(miss)
    for qid in filter(None, a.extra.split(",")):
        reason.setdefault(qid, "再判定")
    agreed = sorted(q for q in qas if q not in reason)
    for qid in random.Random(a.seed).sample(agreed, min(a.sample, len(agreed))):
        reason[qid] = "無作為 (全モデル一致)"
    print(f"判定の対象 {len(reason)} 問:", {k: sum(1 for v in reason.values() if v.startswith(k)) for k in ("食い違い", "再判定", "無作為")})
    if a.dry:
        return

    docs = load_docs(a.variant)
    system = (JUDGE / "prompt.md").read_text(encoding="utf-8") + "\n\n# 社内資料 (全文書)\n" + \
        "\n\n".join(f"## {d['doc_id']} {d['file']}\n{d['text']}" for d in docs)
    out = ROOT / "results" / a.run / f"{a.variant}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["qa_id"] for l in out.open(encoding="utf-8")} if out.exists() else set()
    todo = [q for q in sorted(reason) if q not in done]
    if a.limit:
        todo = todo[:a.limit]

    from openai import OpenAI
    client = OpenAI(api_key=os.environ.get(cfg.get("api_key_env", "OPENAI_API_KEY")), base_url=cfg.get("base_url"), timeout=900)
    # GPT は推論の強さと max_completion_tokens、Kimi は max_tokens で指定する
    opts = ({"max_completion_tokens": cfg["max_completion_tokens"], "reasoning_effort": cfg["reasoning_effort"]}
            if "reasoning_effort" in cfg else {"max_tokens": cfg["max_tokens"]})
    pin, pcache, pout = cfg["price_per_mtok"]

    def job(qid):
        qa = qas[qid]
        ans = "\n\n".join(f"### {m}\n{answers[m].get(qid, '(回答なし)')}" for m in answers)
        prompt = (f"# 質問 {qid} (型: {qa['qtype']})\n基準日: {qa['as_of']}\n質問者: {PERSONAS.get(qa['asker'], '')}\n"
                  f"{qa['question']}\n\n# 用意した正解\n{gold_block(qa)}\n\n# モデルの回答\n{ans}")
        t0 = time.time()
        for attempt in range(3):
            try:
                r = client.chat.completions.create(model=cfg["model"], **opts,
                                                   messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}])
                break
            except Exception as e:
                if attempt == 2:
                    return {"qa_id": qid, "why": reason[qid], "error": str(e)[:300]}
                time.sleep(20 * (attempt + 1))
        text = r.choices[0].message.content or ""
        m = re.search(r"```json\s*(.*?)```", text, re.S)
        try:
            verdict = json.loads(m.group(1) if m else text)
        except json.JSONDecodeError:
            verdict = {"error": "json"}
        u = r.usage
        cached = (getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0)
                  or getattr(u, "cached_tokens", 0) or 0)  # OpenAI / Moonshot で置き場所が違う
        usd = ((u.prompt_tokens - cached) * pin + cached * pcache + u.completion_tokens * pout) / 1e6
        return {"qa_id": qid, "why": reason[qid], **verdict, "raw": text, "model": cfg["model"],
                "in_tokens": u.prompt_tokens, "cached_tokens": cached, "out_tokens": u.completion_tokens,
                "usd": round(usd, 5), "wall_s": round(time.time() - t0, 1)}

    total = 0.0
    with ThreadPoolExecutor(a.workers) as ex, out.open("a", encoding="utf-8") as fp:
        for i, rec in enumerate(ex.map(job, todo), 1):
            fp.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fp.flush()
            total += rec.get("usd") or 0
            print(f"{i}/{len(todo)} {rec['qa_id']} gold={rec.get('gold')} in={rec.get('in_tokens')} "
                  f"cached={rec.get('cached_tokens')} out={rec.get('out_tokens')} ${rec.get('usd')} 計${total:.2f} {rec.get('error', '')}", flush=True)


if __name__ == "__main__":
    main()
