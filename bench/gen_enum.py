"""「全部挙げる」質問を Kimi に書かせる (issue #4)。

正解の集合 (項目ごとの根拠つき) は先に決めておき (qa/enum-candidates.jsonl)、Kimi には社員の言葉の質問・キー・正解の文を書かせる。
集合は関係表と文書から決め、足した文書 (D101〜D250) があっても変わらないことを候補ごとに確かめてある (added_doc_check)。
渡すもの: 候補の集合、各項目の根拠の前後の本文、紛らわしい文書の値 (stale の候補)。
出力は qa/gen_enum/<cid>.json (検証前の生の出力)。検証と仕分けは bench/check_enum.py。

使い方: python3 bench/gen_enum.py [--cids C01,C02] [--workers 6] [--model kimi-k3.1-pro]
"""
import argparse
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from gen_questions import BASE_URL, PERSONAS, load_key

ROOT = Path(__file__).resolve().parent.parent
PRICE = {"input": 2.0, "cached": 0.20, "output": 10.0}  # kimi-k3.1-pro (bench/judge/config_kimi.json と同じ見積もり)

SYSTEM = """あなたは、社内文書の検索システム (RAG) を評価する質問を作る担当です。
架空の会社「ファーンライト株式会社」の社員が、社内の問い合わせ窓口やチャットボットに「当てはまるものを全部」聞く質問を 1 問作ります。
正解の集合 (項目と根拠) は与えます。あなたの仕事は、その集合がちょうど正解になる質問を社員の言葉で書くことです。

守ること:
- 質問は社員がチャットに打つ短い言葉で書く (**60 字以内**、1 文か 2 文)。規程の条番号や文書名をそのまま使わない。口語・略語でよい
- 聞くのは「当てはまるものはどれか (名前・場面・値)」だけにする。**「条件も含めて」「期限や金額も」「それぞれの役割も」のように、項目ごとの詳しい中身を求めない** (文書の細かい条件まで正解に入ってしまい、集合が 1 つに決まらなくなる)
- 答えの観点を質問に並べない (「AとBとCとDについて」「〜は除いて」と列挙しない。質問が答えのヒントになる)。範囲は「いまの」「社員が」「本社の」のような短い言葉 1〜2 個で絞る。集合に入らない似たもの (旧版・案・不採用・他部署・お客様向けの資料の値) は、範囲の言葉で自然に外れるようにする。文書名を出して絞らない
- 「全部」「どれとどれ」など、全部を挙げることを求める質問にする
- answer.keys は項目ごとに 1 組。各組は言い換えの候補のリスト (["経費精算システム", "精算くん"] のように)。**質問文に出てくる語をキーにしない**。回答に書かれやすい短い語にする (長い文をキーにしない)
- answer.stale は、紛らわしい文書の値のうち、挙げたら誤りになるもの。与えた候補から選び、なければ []
- evidence は与えた根拠をそのまま使う (quote を書き換えない)。項目ごとに少なくとも 1 つ
- 集合が質問として不自然、または範囲を言葉で絞りきれないときは、無理に作らず reject に理由を書く

出力は JSON だけ (```json で囲む)。
{"question": "...", "asker": "P1"〜"P5" または null, "as_of": "YYYY-MM-DD", "position": "text" / "table" / "both",
 "answer": {"keys": [[...], ...], "stale": [[...]], "text": "正解の文 (1〜3文)"},
 "evidence": [{"doc_id": "D02", "quote": "..."}], "why_unique": "集合がちょうどこれになる理由 (1〜2文)", "reject": null または "理由"}
"""


def around(text, quote, width=120):
    """根拠の前後の本文 (見つからなければ先頭)"""
    i = text.find(quote[:12])
    i = 0 if i < 0 else i
    return text[max(0, i - width): i + len(quote) + width]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cands", default="qa/enum-candidates.jsonl")
    ap.add_argument("--cids", default="")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--model", default="kimi-k3.1-pro")
    ap.add_argument("--out", default="qa/gen_enum")
    a = ap.parse_args()

    from openai import OpenAI
    client = OpenAI(api_key=load_key(), base_url=BASE_URL, timeout=900)
    docs = {json.loads(l)["doc_id"]: json.loads(l) for l in (ROOT / "work/dirty/extracted.jsonl").open(encoding="utf-8")}
    cands = [json.loads(l) for l in (ROOT / a.cands).open(encoding="utf-8")]
    if a.cids:
        want = set(a.cids.split(","))
        cands = [c for c in cands if c["cid"] in want]
    out_dir = ROOT / a.out
    out_dir.mkdir(parents=True, exist_ok=True)

    def job(c):
        out = out_dir / f"{c['cid']}.json"
        if out.exists():
            return c["cid"], 0.0, "skip"
        items = "\n".join(f"{i}. 項目: {it['key']}\n   根拠: {it['doc_id']}「{it['quote']}」\n   前後の本文: …{around(docs[it['doc_id']]['text'], it['quote'])}…"
                          for i, it in enumerate(c["items"], 1))
        prompt = (f"{PERSONAS}\n\n# 正解の集合 ({c['category']}、{len(c['items'])} 項目)\n"
                  f"質問の案 (直してよい): {c['draft_question']}\n質問者の案: {c.get('asker')}\n基準日: {c['as_of']}\n"
                  f"範囲のメモ: {c.get('scope_note', '')}\n\n{items}\n\n"
                  f"# 紛らわしい文書 (集合に入らない)\n{c.get('added_doc_check', '')}\nstale の候補: {json.dumps(c.get('stale', []), ensure_ascii=False)}\n\n"
                  f"# 気をつける点\n{c.get('risk', '')}")
        t0 = time.time()
        for attempt in range(3):
            try:
                r = client.chat.completions.create(model=a.model, max_tokens=16000,
                                                   messages=[{"role": "system", "content": SYSTEM},
                                                             {"role": "user", "content": prompt}])
                break
            except Exception as e:  # noqa: BLE001
                if attempt == 2:
                    return c["cid"], 0.0, f"error {str(e)[:120]}"
                time.sleep(20 * (attempt + 1))
        u = r.usage
        cached = getattr(u, "cached_tokens", 0) or 0
        cost = ((u.prompt_tokens - cached) * PRICE["input"] + cached * PRICE["cached"] + u.completion_tokens * PRICE["output"]) / 1e6
        text = r.choices[0].message.content or ""
        m = re.search(r"```json\s*(.*?)```", text, re.S)
        try:
            data = json.loads(m.group(1) if m else text)
        except json.JSONDecodeError:
            data = {"error": "json", "raw": text}
        data["_meta"] = {"cid": c["cid"], "model": a.model, "in": u.prompt_tokens, "out": u.completion_tokens,
                         "usd": round(cost, 4), "sec": round(time.time() - t0, 1)}
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        return c["cid"], cost, "ok" if "question" in data else "error"

    total = 0.0
    with ThreadPoolExecutor(a.workers) as ex:
        for cid, cost, st in ex.map(job, cands):
            total += cost
            print(cid, st, f"${cost:.3f}", f"計 ${total:.2f}", flush=True)


if __name__ == "__main__":
    main()
