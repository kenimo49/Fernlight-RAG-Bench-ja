"""全文書をまるごと渡して、Claude 以外のモデルに全問を解かせる (issue #1: 検証の循環を断つ)。

run.py の full と同じ system (指示 + 全文書) と同じ質問文を使い、出力も同じ形 (results/<run>/<variant>/full.jsonl) にする。
採点は bench/score.py をそのまま使える。文書を毎回同じ並びで system の先頭に置くので、2 問目からキャッシュが効く。

使い方: python3 bench/solve_full.py dirty check_kimi [--limit 1] [--workers 4] [--model kimi-k3.1-pro]
"""
import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_questions import BASE_URL, load_key  # noqa: E402
from run import SYSTEM, load_docs, prompt_for  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# 100 万トークンあたりの USD。キャッシュの単価は公表値が見つからないので入力の 1/10 で見積もり、実際は残高で確かめる
PRICE = {"kimi-k3.1-pro": (2.0, 0.20, 10.0), "kimi-k3.1-pro-highspeed": (4.0, 0.40, 20.0), "kimi-k3": (3.0, 0.30, 15.0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variant")
    ap.add_argument("run")
    ap.add_argument("--model", default="kimi-k3.1-pro")
    ap.add_argument("--qa", default="qa/test.jsonl")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()

    from openai import OpenAI
    client = OpenAI(api_key=load_key(), base_url=BASE_URL, timeout=900)
    docs = load_docs(a.variant)
    system = SYSTEM + "\n\n# 社内資料\n" + "\n\n".join(f"## {d['file']}\n{d['text']}" for d in docs)
    qas = [json.loads(l) for l in (ROOT / a.qa).open(encoding="utf-8")]
    out = ROOT / "results" / a.run / a.variant / "full.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {json.loads(l)["qa_id"] for l in out.open(encoding="utf-8")} if out.exists() else set()
    todo = [q for q in qas if q["qa_id"] not in done]
    if a.limit:
        todo = todo[:a.limit]
    pin, pcache, pout = PRICE[a.model]

    def job(qa):
        prompt = prompt_for(qa, None).replace("\n質問:", "\n# 質問\n")
        t0 = time.time()
        for attempt in range(3):
            try:
                r = client.chat.completions.create(model=a.model, max_tokens=16000,
                                                   messages=[{"role": "system", "content": system},
                                                             {"role": "user", "content": prompt}])
                break
            except Exception as e:  # 一時的な 429 / 5xx はやり直す
                if attempt == 2:
                    return {"qa_id": qa["qa_id"], "retrieved": [{"doc_id": "*", "text": "(全文書)"}], "answer": "", "error": str(e)[:300]}
                time.sleep(20 * (attempt + 1))
        u = r.usage
        cached = getattr(u, "cached_tokens", 0) or 0
        usd = ((u.prompt_tokens - cached) * pin + cached * pcache + u.completion_tokens * pout) / 1e6
        return {"qa_id": qa["qa_id"], "retrieved": [{"doc_id": "*", "text": "(全文書)"}],
                "answer": r.choices[0].message.content or "", "model": a.model,
                "finish": r.choices[0].finish_reason, "wall_s": round(time.time() - t0, 2),
                "in_tokens": u.prompt_tokens, "cached_tokens": cached, "out_tokens": u.completion_tokens, "usd_equiv": round(usd, 5)}

    total = 0.0
    with ThreadPoolExecutor(a.workers) as ex, out.open("a", encoding="utf-8") as fp:
        for i, rec in enumerate(ex.map(job, todo), 1):
            fp.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fp.flush()
            total += rec.get("usd_equiv") or 0
            print(f"{i}/{len(todo)} {rec['qa_id']} in={rec.get('in_tokens')} cached={rec.get('cached_tokens')} "
                  f"out={rec.get('out_tokens')} ${rec.get('usd_equiv')} 計${total:.2f} {rec.get('error', '')}", flush=True)


if __name__ == "__main__":
    main()
