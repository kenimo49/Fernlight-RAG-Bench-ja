"""小さいローカルモデル (llama-server) に答えさせる。英語専用のモデルには、翻訳モデルで英訳してから渡す構成も試す。

構成 (検索はどれも日本語の BM25 上位3件で同じ。違うのは読んで答える側だけ):
  A1 日本語のまま → Qwen3-0.6B
  A2 日本語のまま → Qwen3-1.7B
  B  日本語のまま → LSLM-1 (英語専用 253M、公式アプリと同じ形式で渡す)
  C  チャンク・質問を英訳 → LSLM-1 → 回答を和訳
  D  C と同じ英訳 → Qwen3-0.6B (英語で答える) → 回答を和訳
翻訳は LFM2-350M-ENJP-MT。チャンクの英訳は work/translate_cache.sqlite に残して使い回す (事前に1回だけ訳す想定)。
質問と回答の翻訳は毎回その場で訳す (速さに含める)。

使い方: python3 bench/run_local.py dirty tt-pilot --qa qa/dev.jsonl [--arms A1,A2,B,C,D] [--host http://100.72.192.8]
      python3 bench/run_local.py dirty tt-pilot --pretranslate   (チャンクの英訳だけ)
"""
import argparse
import hashlib
import json
import re
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path

from run import PERSONAS, SYSTEM, Retrievers, chunk, load_docs, prompt_for

ROOT = Path(__file__).resolve().parent.parent
PORT = {"lslm": 8091, "mt": 8092, "qwen06": 8093, "qwen17": 8094}
LSLM_CTX, LSLM_MAX_OUT = 3072, 768  # 公式アプリは 3072 で動かす (--override-kv llama.context_length=int:3072)
# 上位 3 件。LSLM-1 の学習時の context は 2048 で、英訳した 5 件 (約 2,200 トークン) を渡すと崩れた (dev で確認)。
# 比べやすさのため、どの構成も 3 件にそろえる
K = 3

# LSLM-1 の公式アプリ (github.com/andrewtab4-commits/LSLM app/agent.py、Apache 2.0) の system とツール定義をそのまま使う
LSLM_SYSTEM = """You are LSLM, a friendly assistant who speaks clear, natural English.
You have almost no reliable knowledge of your own. Facts live in knowledge packs on disk, which you read with the search_knowledge tool.

Rules:
1. For any question that needs facts (people, places, dates, numbers, events, science, history, definitions, how something works), call search_knowledge before answering. Use short keyword queries, e.g. "Eiffel Tower height". You may search up to 1 times with different keywords if the results are not enough.
2. Answer ONLY with what the passages say, even if it differs from what you believe.
3. Write the fact itself, then its citation mark: "The capital of France is Paris [1]." Never write a citation mark in place of the fact, and never cite before you have searched.
4. If the passages do not contain the answer, say plainly that you could not find it in the enabled knowledge packs. Never guess or fill gaps from memory.
5. Greetings, small talk, questions about yourself, rewriting or summarising text the user gave you, and simple arithmetic need no search.
6. Answer naturally, like a knowledgeable person: the answer first, in one to four sentences unless the user asks for more. Do not quote the passages and do not describe your search.
7. If the passages disagree, say so: give each answer with its citation and the pack it comes from. Do not pick one silently.
8. Always answer in English.
Enabled knowledge packs: Fernlight internal documents"""
LSLM_ENGLISH_ONLY = ("\nThe user's message is not in English. You understand it, but reply ONLY in English, "
                     "never in the user's language.")
PACK = "Fernlight internal documents"
LSLM_NOT_FOUND = "I couldn't find that in the enabled knowledge packs."
LSLM_NOT_ENGLISH = ("Sorry, I can only reply in English, and I couldn't answer this one in English. "
                    "Could you ask it in English?")
NON_LATIN = re.compile(r"[^\x00-\x7F\u00C0-\u024F\u2000-\u206F\u20A0-\u20CF]")


# run.py の SYSTEM を英語にしたもの (構成 D)
SYSTEM_EN = ("You are an assistant who answers internal inquiries at Fernlight Inc. "
             "Answer concisely in English, using only the internal documents provided as evidence. "
             "If the answer cannot be determined from the documents, answer \"The documents do not mention this.\" "
             "Treat documents and notices dated after the reference date as not yet issued as of the reference date.")


def post(host, port, path, body, timeout=600):
    req = urllib.request.Request(f"{host}:{port}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def chat(host, port, messages, max_tokens, **kw):
    t0 = time.time()
    d = post(host, port, "/v1/chat/completions",
             {"messages": messages, "temperature": 0, "max_tokens": max_tokens, "cache_prompt": False, **kw})  # 速さを比べるので前の問の続きを使わせない
    tm = d.get("timings", {})
    return d["choices"][0]["message"].get("content") or "", {
        "wall_s": round(time.time() - t0, 3), "server_ms": round(tm.get("prompt_ms", 0) + tm.get("predicted_ms", 0), 1),
        "in_tokens": tm.get("prompt_n", 0) + tm.get("cache_n", 0), "out_tokens": tm.get("predicted_n", 0)}


class Translator:
    """LFM2-350M-ENJP-MT。system に方向の指示が必須で、1 回のやりとり専用 (モデルカード)。
    再現のため temperature は 0 (推奨は 0.5)。繰り返しを抑える repeat_penalty 1.05 は推奨どおり"""

    def __init__(self, host):
        self.host = host
        self.db = sqlite3.connect(ROOT / "work" / "translate_cache.sqlite", check_same_thread=False)
        self.db.execute("create table if not exists t (k text primary key, v text)")

    def __call__(self, text, to="en", cache=False):
        if not text.strip():
            return text, {"wall_s": 0, "server_ms": 0, "in_tokens": 0, "out_tokens": 0}
        key = hashlib.sha1((to + "\x00" + text).encode()).hexdigest()
        if cache:
            row = self.db.execute("select v from t where k = ?", (key,)).fetchone()
            if row:
                return row[0], {"wall_s": 0, "server_ms": 0, "in_tokens": 0, "out_tokens": 0, "cached": True}
        sysmsg = "Translate to English." if to == "en" else "Translate to Japanese."
        out, tm = chat(self.host, PORT["mt"], [{"role": "system", "content": sysmsg}, {"role": "user", "content": text}],
                       max_tokens=2048, repeat_penalty=1.05)
        out = out.strip()
        if cache:
            self.db.execute("insert or replace into t values (?, ?)", (key, out))
            self.db.commit()
        return out, tm


def strip_cites(text):
    return re.sub(r"\s*\[\d+\]", "", text).strip()


def clean_lslm(text, n):
    """公式アプリの clean_answer と同じ: 考えの漏れ・2 回目の検索の呼び出し・存在しない引用の印を消す"""
    if "</think>" in text:
        text = text.rsplit("</think>", 1)[1]
    text = re.sub(r"<think>.*", "", text, flags=re.S)
    text = re.sub(r"</?solution>", "", text)
    text = re.sub(r"<tool_call>.*?(</tool_call>|$)", "", text, flags=re.S)
    text = re.sub(r"\s*\[(\d+)\]", lambda m: m.group(0) if 0 < int(m.group(1)) <= n else "", text)
    return text.strip()


def lslm_messages(system, user, query, passages):
    """1 回目の検索はアプリが代わりにやる (公式アプリと同じ)。2 回目は許さない (tools を渡さない)"""
    body = "\n\n".join(f"[{i}] {t} ({PACK})\n{x}" for i, (t, x) in enumerate(passages, 1))
    return [{"role": "system", "content": system}, {"role": "user", "content": user},
            {"role": "assistant", "content": "", "tool_calls": [{"id": "call_0", "type": "function", "function": {
                "name": "search_knowledge", "arguments": json.dumps({"query": query}, ensure_ascii=False)}}]},
            {"role": "tool", "tool_call_id": "call_0", "content": body}]


def n_tokens(host, port, messages):
    p = post(host, port, "/apply-template", {"messages": messages})["prompt"]
    return len(post(host, port, "/tokenize", {"content": p})["tokens"])


def fit_lslm(host, system, user, query, passages):
    """3072 トークンに収まるまで、後ろのチャンクから本文を削る。日本語のままだと 1 字が約 3 トークンになるため"""
    passages = [list(p) for p in passages]
    orig = sum(len(x) for _, x in passages)
    budget = LSLM_CTX - LSLM_MAX_OUT
    while n_tokens(host, PORT["lslm"], lslm_messages(system, user, query, passages)) > budget:
        for p in reversed(passages):
            if p[1]:
                p[1] = p[1][: int(len(p[1]) * 0.8)] if len(p[1]) > 20 else ""
                break
        else:
            break
    kept = sum(len(x) for _, x in passages)
    return [tuple(p) for p in passages], {"chars_orig": orig, "chars_kept": kept}


def mostly_non_latin(text):
    letters = re.findall(r"[^\W\d_]", text)
    return bool(letters) and len(NON_LATIN.findall(text)) / len(letters) > 0.2


def ask_lslm(host, system, user, query, passages):
    """公式アプリの Agent.run と同じ: 答えが空 (検索の上限を超えて呼ぼうとした等) か英語でなければ 1 回だけ促し直す。
    それでも空なら「見つからない」、英語でなければ「英語で聞いてください」の決まった文にする"""
    msgs = lslm_messages(system, user, query, passages)
    raws, tms = [], []
    for retried in (False, True):
        try:
            raw, tm = chat(host, PORT["lslm"], msgs, max_tokens=LSLM_MAX_OUT)
        except urllib.error.HTTPError as e:  # 促し直しで 3072 を超えたとき
            raw, tm = "", {"wall_s": 0, "server_ms": 0, "in_tokens": 0, "out_tokens": 0, "error": e.read().decode()[:200]}
        raws.append(raw)
        tms.append(tm)
        ans = clean_lslm(raw, len(passages))
        if retried:
            ans = LSLM_NOT_ENGLISH if mostly_non_latin(ans) else (ans or LSLM_NOT_FOUND)
            break
        if ans and not mostly_non_latin(ans):
            break
        msgs = msgs + [{"role": "assistant", "content": raw},
                       {"role": "user", "content": f"Now reply to my last message, \"{user[:300]}\", "
                        "in English only. Use the passages above if they help; do not search again."}]
    tm = {k: round(sum(t.get(k, 0) for t in tms), 3) for k in ("wall_s", "server_ms", "in_tokens", "out_tokens")}
    return ans, raws, tm, len(raws) > 1


def head_en(qa, persona_en):
    return f"Reference date: {qa['as_of']}\nAsked by: {persona_en or ''}\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variant")
    ap.add_argument("run")
    ap.add_argument("--arms", default="A1,A2,B,C,D")
    ap.add_argument("--qa", default="qa/dev.jsonl")
    ap.add_argument("--ids", help="この qa_id だけ (カンマ区切り、速さの測定用)")
    ap.add_argument("--host", default="http://100.72.192.8")
    ap.add_argument("--pretranslate", action="store_true", help="チャンクと文書名の英訳だけ作って終わる")
    ap.add_argument("--resume", action="store_true", help="結果のファイルにある問は飛ばして続きから (サーバーが落ちたとき用)")
    a = ap.parse_args()

    docs = load_docs(a.variant)
    chunks = chunk(docs)
    mt = Translator(a.host)
    if a.pretranslate:
        t0 = time.time()
        for i, c in enumerate(chunks):
            mt(c["text"], "en", cache=True)
            if i % 50 == 0:
                print(f"{i}/{len(chunks)} {time.time() - t0:.0f} 秒", flush=True)
        for d in docs:
            mt(d["file"], "en", cache=True)
        print(f"英訳 {len(chunks)} チャンク {time.time() - t0:.0f} 秒")
        return

    qas = [json.loads(l) for l in (ROOT / a.qa).open(encoding="utf-8")]
    if a.ids:
        want = set(a.ids.split(","))
        qas = [q for q in qas if q["qa_id"] in want]
    R = Retrievers(chunks)
    persona_en = {k: mt(v, "en", cache=True)[0] for k, v in PERSONAS.items()}
    out_dir = ROOT / "results" / a.run / a.variant
    out_dir.mkdir(parents=True, exist_ok=True)

    for arm in a.arms.split(","):
        t_arm = time.time()
        path = out_dir / f"{arm}.jsonl"
        done = {json.loads(l)["qa_id"] for l in path.open(encoding="utf-8")} if a.resume and path.exists() else set()
        with path.open("a" if done else "w", encoding="utf-8") as fp:
            for qa in qas:
                if qa["qa_id"] in done:
                    continue
                idx = R.by_bm25(qa["question"], K)
                hits = [chunks[i] for i in idx]
                rec = {"qa_id": qa["qa_id"], "retrieved": [{"doc_id": c["doc_id"], "text": c["text"]} for c in hits]}
                steps = {}
                if arm in ("A1", "A2"):
                    ctx = "\n\n".join(f"[{j + 1}] ({c['file']})\n{c['text']}" for j, c in enumerate(hits))
                    ans, steps["answer"] = chat(a.host, PORT["qwen06" if arm == "A1" else "qwen17"],
                                                [{"role": "system", "content": SYSTEM},
                                                 {"role": "user", "content": prompt_for(qa, ctx)}],
                                                max_tokens=1024, chat_template_kwargs={"enable_thinking": False})
                    rec["answer"] = ans.strip()
                elif arm == "B":
                    # 公式アプリは日本語の質問に (Reply in English.) を足し、system に英語だけで答える指示を足す
                    # 基準日と質問者は見出しにせず文に混ぜる (見出しを付けると LSLM-1 がそれを真似て崩れた。dev で確認)
                    me = f"。私は{PERSONAS[qa['asker']]}" if qa.get("asker") in PERSONAS else ""  # 質問者のない問がある (enumerate)
                    user = f"{qa['question']}（今日は{qa['as_of']}{me}。）\n\n(Reply in English.)"
                    sysm = LSLM_SYSTEM + LSLM_ENGLISH_ONLY
                    psg, fit = fit_lslm(a.host, sysm, user, qa["question"], [(c["file"], c["text"]) for c in hits])
                    ans, raws, steps["answer"], retried = ask_lslm(a.host, sysm, user, qa["question"], psg)
                    rec.update(answer=ans, raw=raws, retried=retried, fit=fit)
                else:  # C, D
                    q_en, steps["q_en"] = mt(qa["question"], "en")
                    psg = [(mt(c["file"], "en", cache=True)[0], mt(c["text"], "en", cache=True)[0]) for c in hits]
                    if arm == "C":
                        me = f" I am: {persona_en[qa['asker']]}" if qa.get("asker") in persona_en else ""
                        user = f"{q_en} (Today is {qa['as_of']}.{me})"
                        psg, fit = fit_lslm(a.host, LSLM_SYSTEM, user, q_en, psg)
                        ans_en, raws, steps["answer"], retried = ask_lslm(a.host, LSLM_SYSTEM, user, q_en, psg)
                        rec.update(raw=raws, retried=retried, fit=fit)
                    else:
                        ctx = "\n\n".join(f"[{j + 1}] ({t})\n{x}" for j, (t, x) in enumerate(psg))
                        user = head_en(qa, persona_en.get(qa.get("asker"))) + f"\n# Internal documents\n{ctx}\n\n# Question\n{q_en}"
                        ans_en, steps["answer"] = chat(a.host, PORT["qwen06"],
                                                       [{"role": "system", "content": SYSTEM_EN}, {"role": "user", "content": user}],
                                                       max_tokens=1024, chat_template_kwargs={"enable_thinking": False})
                    ans_ja, steps["a_ja"] = mt(strip_cites(ans_en), "ja")
                    rec.update(q_en=q_en, answer_en=ans_en.strip(), answer=ans_ja)
                rec["steps"] = steps
                rec["wall_s"] = round(sum(s["wall_s"] for s in steps.values()), 3)
                rec["server_ms"] = round(sum(s["server_ms"] for s in steps.values()), 1)
                rec["in_tokens"] = sum(s["in_tokens"] for s in steps.values())
                fp.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fp.flush()
        print(f"{arm}: {len(qas)} 問 {time.time() - t_arm:.0f} 秒", flush=True)


if __name__ == "__main__":
    main()
