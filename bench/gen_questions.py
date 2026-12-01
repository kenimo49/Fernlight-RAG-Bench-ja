"""本番用の質問を Kimi に作らせる (文書を書いた Claude とは別系統のモデル)。

文書ごとに 1 回呼ぶ。渡すもの: その文書の本文 (汚れあり版から取り出したテキスト)、台帳でつながる文書の本文、
その文書の汚れの台帳の行、会社の設定の要点 (登場人物・別名)。
出力は qa/gen/<doc_id>.json (検証前の生の出力)。検証と仕分けは bench/check_questions.py。

使い方: python3 bench/gen_questions.py [--docs D02,D05] [--workers 4] [--model kimi-k3.1-pro-highspeed]
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = "https://api.moonshot.ai/v1"
PRICE = {"input": 3.0, "cached": 0.30, "output": 15.0}

SYSTEM = """あなたは、社内文書の検索システム (RAG) を評価する質問を作る担当です。
架空の会社「ファーンライト株式会社」の社内文書を読み、社員が社内の問い合わせ窓口やチャットボットに実際に聞きそうな質問と、その正解を作ります。

守ること:
- 質問は社員の言葉で書く。規程の条番号や文書名をそのまま使わない (「出張旅費規程第5条の日当は」ではなく「来月の大阪出張、日当いくら出る?」)。口語・略語・言い間違いに近い呼び名も使ってよい
- 正解は与えた文書から 1 つに決まること。決まらない質問は作らない。基準日 (as_of) と質問者 (asker) で答えが変わる質問は、それを必ず指定する
- 根拠 (evidence) の quote は、与えた本文から**一字一句そのまま**コピーした 15〜60 字の文字列。表の行は「 | 」区切りの 1 行をそのまま使ってよい。言い換え・要約は禁止
- answer.keys は正解の回答に必ず含まれる語のリスト。各要素は言い換えの候補のリスト ([["14日", "2週間"], ["経費精算システム", "精算くん", "EX"]] のように)。数字は「20,800」「20800」のどちらでもよい
- answer.stale は、汚れに引っかかったときに出そうな誤りの値 (古い版の値、案の値、他社のサンプルの値など)。なければ []
- 質問の型 qtype: single (1か所) / multi_hop (2か所以上を組み合わせる) / enumerate (全部挙げる。answer.keys に各項目) / as_of (時点で答えが変わる) / unanswerable (文書に答えがない。answer は {"unanswerable_kind": "near_topic" または "no_topic"}、evidence は近い話題の場所か空)
- 汚れの台帳の行をできるだけ狙う。狙った台帳の ID を ledger に入れる
- 答えが一般常識で分かる質問は作らない (会社に固有の値・手順・部署に正解が依存すること)
- 1 問で聞くことは 1 つ。「〜と〜と〜を教えて」のように詰め込まない
- answer.keys は 3 グループまで (enumerate は項目の数だけ、最大 6)。**質問文に出てくる語をキーにしない** (質問をなぞるだけで正解になるため)。キーは答えの核心 (金額・日数・部署・承認者・システム・可否) だけにする
- 作る問のうち 1 問は、近い話題が文書にあるのに答えが書かれていない unanswerable にしてよい (全体の 1 割くらいが目安)

出力は JSON だけ (```json で囲む)。{"questions": [ ... ]}。各要素:
{"question": "...", "asker": "P1"〜"P5" または null, "as_of": "YYYY-MM-DD", "qtype": "...", "position": "text" / "table" / "both",
 "dirt": ["VER", ...], "ledger": ["X0001", ...], "answer": {"keys": [[...]], "stale": [[...]], "text": "正解の文 (1〜2文)"},
 "evidence": [{"doc_id": "D02", "quote": "..."}], "why_unique": "答えが1つに決まる理由 (1文)"}
"""

PERSONAS = """登場人物 (asker):
P1 開発第2部の一般社員 (職位区分4級)。大阪支社勤務。入社2年目
P2 人事総務部の課長 (3級)。本社勤務
P3 営業部の部長 (2級)。本社勤務。海外出張あり
P4 カスタマーサクセス部の主任 (4級)。福岡支社勤務。在宅勤務が週3日
P5 プロダクト部の一般社員 (4級)。本社勤務。2025年10月入社
基準日 (as_of) は特に理由がなければ 2025-11-15。"""


def load_key():
    """環境変数 MOONSHOT_API_KEY か、リポジトリ直下の .env (commit しない) から読む"""
    if os.environ.get("MOONSHOT_API_KEY"):
        return os.environ["MOONSHOT_API_KEY"]
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith("MOONSHOT_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"')
    sys.exit("MOONSHOT_API_KEY がない (環境変数か .env に)")


def ledger_rows():
    rows = {}
    for p in [ROOT / "design/ledger-draft.md", *sorted((ROOT / "design/ledger-parts").glob("D*.md"))]:
        for line in p.read_text(encoding="utf-8").splitlines():
            m = re.match(r"\|\s*(X\d+)\s*\|", line)
            if m:
                rows[m.group(1)] = line
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", default="")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--model", default="kimi-k3.1-pro-highspeed")
    ap.add_argument("--n", default="4〜5")
    a = ap.parse_args()

    from openai import OpenAI
    client = OpenAI(api_key=load_key(), base_url=BASE_URL)
    docs = {json.loads(l)["doc_id"]: json.loads(l) for l in (ROOT / "work/dirty/extracted.jsonl").open(encoding="utf-8")}
    led = ledger_rows()
    targets = a.docs.split(",") if a.docs else sorted(docs)
    out_dir = ROOT / "qa/gen"
    out_dir.mkdir(parents=True, exist_ok=True)

    def job(doc_id):
        out = out_dir / f"{doc_id}.json"
        if out.exists():
            return doc_id, 0.0, "skip"
        # その文書を「場所」に持つ台帳の行 (見本の分は場所の列に文書 ID が出る)
        mine = [r for r in led.values() if re.search(rf"\|\s*X\d+\s*\|[^|]*\|[^|]*(?<![A-Za-z0-9]){doc_id}(?!\d)", r)]
        related = set(re.findall(r"(?<![A-Za-z0-9])D\d\d(?!\d)", " ".join(mine))) - {doc_id}
        ctx = f"## {doc_id} ({docs[doc_id]['file']})\n{docs[doc_id]['text']}\n"
        budget = 14000
        for r in sorted(related):
            if r in docs and budget > 0:
                t = docs[r]["text"][:budget]
                ctx += f"\n## {r} ({docs[r]['file']})\n{t}\n"
                budget -= len(t)
        prompt = (f"{PERSONAS}\n\n# 主な文書: {doc_id}\nこの文書を主な根拠にする質問を {a.n} 問作ってください。"
                  f"関係する文書も根拠に使ってよい (複数か所・時点・食い違いの質問)。\n\n"
                  f"# この文書の汚れの台帳\n| ID | 種類 | 場所 | 関係する場所 | 正解を決める規則 | 汚れなし版 |\n"
                  + "\n".join(mine) + f"\n\n# 文書の本文\n{ctx}")
        t0 = time.time()
        r = client.chat.completions.create(model=a.model, max_tokens=24000,
                                           messages=[{"role": "system", "content": SYSTEM},
                                                     {"role": "user", "content": prompt}])
        u = r.usage
        cached = getattr(u, "cached_tokens", 0) or 0
        cost = ((u.prompt_tokens - cached) * PRICE["input"] + cached * PRICE["cached"] + u.completion_tokens * PRICE["output"]) / 1e6
        text = r.choices[0].message.content or ""
        m = re.search(r"```json\s*(.*?)```", text, re.S)
        raw = m.group(1) if m else text
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = {"error": "json", "raw": text}
        data["_meta"] = {"doc_id": doc_id, "model": a.model, "related": sorted(related), "ledger": [x.split("|")[1].strip() for x in mine],
                         "in": u.prompt_tokens, "out": u.completion_tokens, "usd": round(cost, 4), "sec": round(time.time() - t0, 1)}
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        return doc_id, cost, "ok" if "questions" in data else "error"

    total = 0.0
    with ThreadPoolExecutor(a.workers) as ex:
        for doc_id, cost, st in ex.map(job, targets):
            total += cost
            print(doc_id, st, f"${cost:.3f}", f"計 ${total:.2f}", flush=True)


if __name__ == "__main__":
    main()
