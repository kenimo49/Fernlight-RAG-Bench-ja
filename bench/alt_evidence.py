"""同じ値を書いた別の文書を、根拠の代わり (alt) として足す (issue #2)。

qa/test.jsonl の根拠は、質問を作るときに見た 1 か所だけを持つ。同じ値が別の文書 (現行の規程の別表、FAQ など) にも
書いてあると、そこを取った検索が根拠の再現率で 0 になる。ここでは代わりになる箇所を探して qa/test-alt-evidence.jsonl に置く。
qa/test.jsonl は事前登録の sha256 があるので変えない。

手順:
  1. cands  : 根拠の文字列に含まれる正解のキーを、ほかの行から機械で探す。前後の行との文字の重なりで並べ、上位だけ残す
  2. judge  : 候補ごとに「元の根拠の代わりになるか」を判定させる。--judge kimi と --judge claude を別々に回す
  3. merge  : 両方が yes の候補だけを採る。割れたものは work/alt/disagree.md に出して人が見る

使い方:
  python3 bench/alt_evidence.py cands
  python3 bench/alt_evidence.py judge --judge kimi [--workers 4]
  python3 bench/alt_evidence.py judge --judge claude [--workers 2]
  python3 bench/alt_evidence.py merge
"""
import argparse
import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score import norm  # noqa: E402
from gen_questions import BASE_URL, PERSONAS, PRICE, load_key  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "work" / "alt"
VARIANTS = ("dirty", "clean")
TOP = 8          # 根拠 1 つあたりに残す候補の数
MIN_SCORE = 0.12  # 質問と根拠の文字の 2-gram が、候補の前後にどれだけあるか (キーの分は除く)


def bigrams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)}


def contains(text, key):
    """数字で始まる・終わるキーは、前後が数字でないときだけ一致にする (2200 が 22000 に当たらないように)"""
    pat = ("(?<![0-9])" if key[0].isdigit() else "") + re.escape(key) + ("(?![0-9])" if key[-1].isdigit() else "")
    return re.search(pat, text) is not None


def evidence_for(qa, variant):
    if variant == "clean":
        return qa.get("evidence_by_variant", {}).get("clean", qa["evidence"])
    return qa["evidence"]


def context(lines, i):
    """候補の行の前後。表の行なら、表の頭 (と直前の見出し) まで戻る"""
    start = max(0, i - 3)
    if "|" in lines[i]:
        j = i
        while j > 0 and "|" in lines[j - 1]:
            j -= 1
        start = min(start, max(0, j - 1))
    return "\n".join(lines[start:i + 2])


def cut(line, raw_keys):
    """検索の採点に使う文字列。長い行はキーのまわりだけにする (チャンクの境目で切れにくくする)"""
    if len(line) <= 80:
        return line.strip()
    pos = [(line.find(k), line.find(k) + len(k)) for k in raw_keys if k in line]
    if not pos:
        return line.strip()
    a, b = min(p[0] for p in pos), max(p[1] for p in pos)
    return line[max(0, a - 30):b + 30].strip()


def cmd_cands(_):
    qas = [json.loads(l) for l in (ROOT / "qa/test.jsonl").open(encoding="utf-8")]
    docs = {v: {json.loads(l)["doc_id"]: json.loads(l)["text"].split("\n")
                for l in (ROOT / "work" / v / "extracted.jsonl").open(encoding="utf-8")} for v in VARIANTS}
    full = {v: {d: norm("\n".join(ls)) for d, ls in docs[v].items()} for v in VARIANTS}
    OUT.mkdir(parents=True, exist_ok=True)
    n_q = n_c = 0
    with (OUT / "cands.jsonl").open("w", encoding="utf-8") as f:
        for qa in qas:
            if "keys" not in qa["answer"]:
                continue
            items = []
            for v in VARIANTS:
                for ei, e in enumerate(evidence_for(qa, v) or []):
                    nq = norm(e["quote"])
                    keys, raw = [], []
                    for g in qa["answer"]["keys"]:
                        hit = [a for a in g if norm(a) in nq]
                        if hit:
                            k = min(hit, key=lambda a: len(norm(a)))
                            if len(norm(k)) >= 3:
                                keys.append(norm(k))
                                raw += hit
                    if not keys:
                        continue
                    ref = bigrams(norm(qa["question"]) + nq)
                    for k in keys:
                        ref -= bigrams(k)
                    found = []
                    for d, lines in docs[v].items():
                        for i, line in enumerate(lines):
                            nl = norm(line)
                            if not all(contains(nl, k) for k in keys) or nq in nl or (d == e["doc_id"] and nl in nq):
                                continue
                            ctx = context(lines, i)
                            s = len(ref & bigrams(norm(ctx))) / max(1, len(ref))
                            if s >= MIN_SCORE:
                                found.append((round(s, 3), d, cut(line, raw), ctx))
                    found.sort(key=lambda x: -x[0])
                    for s, d, quote, ctx in found[:TOP]:
                        items.append({"variant": v, "ev": ei, "ev_doc": e["doc_id"], "ev_quote": e["quote"],
                                      "doc_id": d, "quote": quote, "context": ctx, "score": s})
            # 汚れあり版・汚れなし版で同じ候補は 1 つにまとめ、どの版の本文にあるかを持つ
            merged = {}
            for it in items:
                key = (it["ev_quote"], it["doc_id"], it["quote"])
                if key not in merged:
                    it = dict(it, variants=[v for v in VARIANTS if norm(it["quote"]) in full[v].get(it["doc_id"], "")])
                    del it["variant"]
                    merged[key] = it
            if merged:
                cands = list(merged.values())
                for ci, c in enumerate(cands):
                    c["cid"] = f"C{ci + 1}"
                f.write(json.dumps({"qa_id": qa["qa_id"], "cands": cands}, ensure_ascii=False) + "\n")
                n_q += 1
                n_c += len(cands)
    print(f"候補 {n_c} 件 / 質問 {n_q} 問 → {OUT / 'cands.jsonl'}")


SYSTEM = """あなたは、社内文書の検索システム (RAG) の評価データの正解を点検する担当です。
質問ごとに、正解と、正解の根拠 (元の根拠) と、同じ値が書いてあるほかの箇所 (候補) を渡します。
候補ごとに、その箇所が元の根拠の代わりになるかを判定してください。

代わりになる (yes) のは、次をすべて満たすときだけです:
- 候補の箇所 (前後の文脈を含む) だけを読んで、元の根拠と同じ事実が分かる。値がたまたま同じでも、別の項目・別の人・別の条件の値なら no
- 質問が問う時点で有効な内容として書かれている。問う時点はふつう基準日 (as_of) だが、質問が過去の出来事 (たとえば改正前に出発した出張) を聞いていれば、その時点に有効だった内容。
  問う時点に有効でない版・採られなかった案・他社の例として書かれているなら no。古い版の文書が古い値を「いまの値」として書いている場合は、問う時点がその版の有効な期間でなければ no
- 質問者 (asker) に当てはまる (職位・勤務地・部署で値が変わるときは、質問者の区分の値であること)
元の根拠が答えの一部 (たとえば参照先の規程名) しか持たないときは、その一部と同じことが分かれば yes です。

出力は JSON だけ (```json で囲む)。{"verdicts": [{"cid": "C1", "verdict": "yes" または "no", "reason": "1文"}]}。
渡した候補はすべて判定してください。"""


def prompt_for(qa, rec):
    lines = [PERSONAS, "", f"# 質問 {qa['qa_id']}", f"質問: {qa['question']}",
             f"質問者: {qa.get('asker')}　基準日: {qa['as_of']}", f"正解: {qa['answer']['text']}", "", "# 元の根拠"]
    for e in qa["evidence"]:
        lines.append(f"- {e['doc_id']}: {e['quote']}")
    clean = qa.get("evidence_by_variant", {}).get("clean")
    if clean and clean != qa["evidence"]:
        lines.append("(汚れなし版の根拠)")
        for e in clean:
            lines.append(f"- {e['doc_id']}: {e['quote']}")
    lines += ["", "# 候補"]
    for c in rec["cands"]:
        lines += [f"## {c['cid']} (元の根拠 {c['ev_doc']}「{c['ev_quote']}」の代わりか)",
                  f"文書 {c['doc_id']} の箇所: {c['quote']}", "前後の文脈:", "```", c["context"], "```", ""]
    return "\n".join(lines)


def parse(text):
    m = re.search(r"```json\s*(.*?)```", text, re.S)
    raw = m.group(1) if m else text[text.find("{"):text.rfind("}") + 1]
    return json.loads(raw)["verdicts"]


def judge_kimi(client, model, prompt):
    r = client.chat.completions.create(model=model, max_tokens=16000,
                                       messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}])
    u = r.usage
    cached = getattr(u, "cached_tokens", 0) or 0
    cost = ((u.prompt_tokens - cached) * PRICE["input"] + cached * PRICE["cached"] + u.completion_tokens * PRICE["output"]) / 1e6
    return r.choices[0].message.content or "", cost


def judge_claude(model, prompt):
    r = subprocess.run(["claude", "-p", "--model", model, "--output-format", "json",
                        "--system-prompt", SYSTEM, "--tools", "", "--setting-sources", ""],
                       input=prompt, capture_output=True, text=True, timeout=600)
    d = json.loads(r.stdout)
    return d.get("result", ""), 0.0


def cmd_judge(a):
    qas = {json.loads(l)["qa_id"]: json.loads(l) for l in (ROOT / "qa/test.jsonl").open(encoding="utf-8")}
    recs = [json.loads(l) for l in (OUT / "cands.jsonl").open(encoding="utf-8")]
    out = OUT / f"judge-{a.judge}.jsonl"
    done = {json.loads(l)["qa_id"] for l in out.open(encoding="utf-8")} if out.exists() else set()
    todo = [r for r in recs if r["qa_id"] not in done]
    if a.ids:
        todo = [r for r in todo if r["qa_id"] in a.ids.split(",")]
    if a.limit:
        todo = todo[:a.limit]
    if a.judge == "kimi":
        from openai import OpenAI
        client = OpenAI(api_key=load_key(), base_url=BASE_URL)
        model = a.model or "kimi-k3.1-pro-highspeed"
        call = lambda p: judge_kimi(client, model, p)  # noqa: E731
    else:
        model = a.model or "opus"
        call = lambda p: judge_claude(model, p)  # noqa: E731

    def job(rec):
        p = prompt_for(qas[rec["qa_id"]], rec)
        for attempt in range(3):
            try:
                text, cost = call(p)
                vs = {v["cid"]: v for v in parse(text)}
                missing = [c["cid"] for c in rec["cands"] if c["cid"] not in vs]
                if missing:
                    raise ValueError(f"判定のない候補 {missing}")
                return {"qa_id": rec["qa_id"], "judge": a.judge, "model": model, "cost_usd": round(cost, 5),
                        "verdicts": [vs[c["cid"]] for c in rec["cands"]]}
            except Exception as ex:  # noqa: BLE001
                err = str(ex)[:300]
                time.sleep(5 * (attempt + 1))
        return {"qa_id": rec["qa_id"], "judge": a.judge, "model": model, "error": err}

    total = 0.0
    with out.open("a", encoding="utf-8") as f, ThreadPoolExecutor(a.workers) as ex:
        for i, res in enumerate(ex.map(job, todo), 1):
            if "error" in res:
                print(f"[{i}/{len(todo)}] {res['qa_id']} 失敗: {res['error']}", flush=True)
                continue
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
            f.flush()
            total += res["cost_usd"]
            yes = sum(v["verdict"] == "yes" for v in res["verdicts"])
            print(f"[{i}/{len(todo)}] {res['qa_id']} yes {yes}/{len(res['verdicts'])} (累計 ${total:.2f})", flush=True)


def cmd_merge(_):
    recs = {json.loads(l)["qa_id"]: json.loads(l) for l in (OUT / "cands.jsonl").open(encoding="utf-8")}
    qas = {json.loads(l)["qa_id"]: json.loads(l) for l in (ROOT / "qa/test.jsonl").open(encoding="utf-8")}
    j = {}
    for name in ("kimi", "claude"):
        p = OUT / f"judge-{name}.jsonl"
        j[name] = {json.loads(l)["qa_id"]: json.loads(l) for l in p.open(encoding="utf-8")} if p.exists() else {}
    missing = [q for q in recs if q not in j["kimi"] or q not in j["claude"]]
    if missing:
        sys.exit(f"判定がそろっていない質問が {len(missing)} 問 (例: {missing[:5]})")
    out_rows, dis = [], []
    stats = {"yes": 0, "no": 0, "split": 0}
    for qid, rec in recs.items():
        kv = {v["cid"]: v for v in j["kimi"][qid]["verdicts"]}
        cv = {v["cid"]: v for v in j["claude"][qid]["verdicts"]}
        alts = []
        for c in rec["cands"]:
            a, b = kv[c["cid"]]["verdict"], cv[c["cid"]]["verdict"]
            if a == b == "yes":
                stats["yes"] += 1
                alts.append({"ev_doc": c["ev_doc"], "ev_quote": c["ev_quote"], "doc_id": c["doc_id"],
                             "quote": c["quote"], "variants": c["variants"]})
            elif a == b:
                stats["no"] += 1
            else:
                stats["split"] += 1
                dis.append((qid, c, kv[c["cid"]], cv[c["cid"]]))
        if alts:
            out_rows.append({"qa_id": qid, "alts": alts})
    with (ROOT / "qa/test-alt-evidence.jsonl").open("w", encoding="utf-8") as f:
        for r in out_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (OUT / "disagree.md").open("w", encoding="utf-8") as f:
        f.write(f"# 判定が割れた候補 ({len(dis)} 件)\n\n採用していない。人が見て、代わりになるものは qa/test-alt-evidence.jsonl に手で足す。\n\n")
        for qid, c, k, cl in dis:
            qa = qas[qid]
            f.write(f"## {qid} {c['cid']}\n- 質問: {qa['question']} (質問者 {qa.get('asker')}、基準日 {qa['as_of']})\n"
                    f"- 正解: {qa['answer']['text']}\n- 元の根拠: {c['ev_doc']}「{c['ev_quote']}」\n"
                    f"- 候補: {c['doc_id']}「{c['quote']}」\n- Kimi: {k['verdict']} — {k['reason']}\n"
                    f"- Claude: {cl['verdict']} — {cl['reason']}\n\n```\n{c['context']}\n```\n\n")
    print(f"両方 yes {stats['yes']} / 両方 no {stats['no']} / 割れた {stats['split']}")
    print(f"→ qa/test-alt-evidence.jsonl ({len(out_rows)} 問)、割れたものは {OUT / 'disagree.md'}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("cands")
    p = sub.add_parser("judge")
    p.add_argument("--judge", choices=["kimi", "claude"], required=True)
    p.add_argument("--model", default="")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--ids", default="", help="この質問だけ (Q1008,Q1036)")
    sub.add_parser("merge")
    a = ap.parse_args()
    {"cands": cmd_cands, "judge": cmd_judge, "merge": cmd_merge}[a.cmd](a)


if __name__ == "__main__":
    main()
