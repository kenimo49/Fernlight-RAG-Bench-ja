"""見本の質問で、検索の方法ごとに Claude (サブスク、claude -p) に答えさせる。

方法: none (検索なし) / full (全文をまるごと) / bm25 / vector (ruri-v3-310m) / hybrid (BM25+ベクトルを RRF、bge-reranker-v2-m3 で並べ替え)
使い方: python3 bench/run.py dirty pilot1 [--methods none,full,bm25,vector,hybrid] [--model haiku] [--workers 4]
"""
import argparse
import json
import os
import re
import subprocess
import tempfile
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
K = 5

PERSONAS = {
    "P1": "開発第2部の一般社員 (職位区分4級)。大阪支社勤務。入社2年目",
    "P2": "人事総務部の課長 (職位区分3級)。本社勤務",
    "P3": "営業部の部長 (職位区分2級)。本社勤務",
    "P4": "カスタマーサクセス部の主任 (職位区分4級)。福岡支社勤務。在宅勤務が週3日",
    "P5": "プロダクト部の一般社員 (職位区分4級)。本社勤務。2025年10月入社",
}

SYSTEM = ("あなたはファーンライト株式会社の社内問い合わせに答えるアシスタントです。"
          "与えられた社内資料だけを根拠に、日本語で簡潔に答えてください。"
          "資料から答えが分からないときは「資料に記載がありません」と答えてください。"
          "基準日より後の日付の文書・お知らせは、基準日の時点ではまだ出ていないものとして扱ってください。")
SYSTEM_NONE = ("あなたはファーンライト株式会社の社内問い合わせに答えるアシスタントです。社内資料は渡されません。"
               "分かる範囲で日本語で簡潔に答え、分からなければ「分かりません」と答えてください。")


def load_docs(variant):
    return [json.loads(l) for l in (ROOT / "work" / variant / "extracted.jsonl").open(encoding="utf-8")]


def chunk(docs, size=400, overlap=80):
    """素朴な切り方: 文書ごとに 400 字ずつ、80 字重ねて切る。"""
    chunks = []
    for d in docs:
        t = d["text"]
        i = 0
        while i < len(t):
            chunks.append({"doc_id": d["doc_id"], "file": d["file"], "text": t[i:i + size]})
            if i + size >= len(t):
                break
            i += size - overlap
    return chunks


def tokenize(text):
    from fugashi import Tagger
    global _TAGGER
    if "_TAGGER" not in globals():
        _TAGGER = Tagger()
    text = unicodedata.normalize("NFKC", text)
    return [w.surface for w in _TAGGER(text) if w.feature.pos1 not in ("助詞", "助動詞", "補助記号", "空白")]


class Retrievers:
    def __init__(self, chunks):
        from rank_bm25 import BM25Okapi
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in chunks])
        self._emb = None
        self._rr = None

    def emb(self):
        if self._emb is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer("cl-nagoya/ruri-v3-310m", device="cpu")
            self._emb = self._model.encode(["検索文書: " + c["text"] for c in self.chunks],
                                           normalize_embeddings=True, batch_size=16)
        return self._emb

    def by_bm25(self, q, k):
        s = self.bm25.get_scores(tokenize(q))
        return sorted(range(len(s)), key=lambda i: -s[i])[:k]

    def by_vector(self, q, k):
        e = self.emb()
        qv = self._model.encode(["検索クエリ: " + q], normalize_embeddings=True)[0]
        s = e @ qv
        return sorted(range(len(s)), key=lambda i: -s[i])[:k]

    def by_hybrid(self, q, k):
        a, b = self.by_bm25(q, 20), self.by_vector(q, 20)
        score = {}
        for rank in (a, b):
            for r, i in enumerate(rank):
                score[i] = score.get(i, 0) + 1 / (60 + r)
        cands = sorted(score, key=lambda i: -score[i])[:20]
        # rerank の点数は (質問, チャンクの本文) ごとに保存して使い回す。版が違ってもほとんどのチャンクは同じなので
        import hashlib, sqlite3
        db = sqlite3.connect(ROOT / "work" / "rerank_cache.sqlite")
        db.execute("create table if not exists s (k text primary key, v real)")
        keys = [hashlib.sha1((q + "\x00" + self.chunks[i]["text"]).encode()).hexdigest() for i in cands]
        have = {k: v for k, v in db.execute(f"select k, v from s where k in ({','.join('?' * len(keys))})", keys)}
        todo = [j for j, k in enumerate(keys) if k not in have]
        if todo:
            if self._rr is None:
                from sentence_transformers import CrossEncoder
                self._rr = CrossEncoder("BAAI/bge-reranker-v2-m3", device="cpu")
            new = self._rr.predict([(q, self.chunks[cands[j]]["text"]) for j in todo])
            for j, v in zip(todo, new):
                have[keys[j]] = float(v)
            db.executemany("insert or replace into s values (?, ?)", [(keys[j], have[keys[j]]) for j in todo])
            db.commit()
        db.close()
        rs = [have[k] for k in keys]
        return [i for _, i in sorted(zip(rs, cands), key=lambda x: -x[0])][:k]


def prompt_for(qa, context):
    head = f"基準日: {qa['as_of']}\n質問者: {PERSONAS.get(qa['asker'], '')}\n"
    if context is None:
        return head + f"\n質問: {qa['question']}"
    return head + f"\n# 社内資料\n{context}\n\n# 質問\n{qa['question']}"


EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# アドレスの一部 (ドメインだけなど) が出ることもある。伏せる語は repo に書かず、環境変数で渡す (カンマ区切り)
EXTRA = [w for w in os.environ.get("SCRUB_EXTRA", "").split(",") if w]


def scrub(text):
    """claude -p は system を差し替えても、アカウントのメールアドレスと作業ディレクトリをモデルに渡す。
    答えに出ることがある (検索なしの方法で「…のメールアドレスから問い合わせて」など) ので、公開する前に伏せる"""
    text = EMAIL.sub("[メールアドレス]", text).replace(str(Path.home()), "~")
    for w in EXTRA:
        text = text.replace(w, "[メールアドレス]")
    return text


def ask(model, system, prompt):
    t0 = time.time()
    # 長い system (まるごと渡す方法の全文) は引数に載らないのでファイルで渡す。同じ前置きはキャッシュされる
    sp = ["--system-prompt-file", system[5:]] if system.startswith("file:") else ["--system-prompt", system]
    r = subprocess.run(["claude", "-p", "--model", model, "--output-format", "json",
                        *sp, "--tools", "", "--setting-sources", ""],
                       input=prompt, capture_output=True, text=True, timeout=300,
                       cwd=tempfile.gettempdir())  # リポジトリの場所をモデルに見せない
    wall = time.time() - t0
    try:
        d = json.loads(r.stdout)
    except json.JSONDecodeError:
        return {"answer": "", "error": (r.stdout + r.stderr)[-500:], "wall_s": wall}
    u = d.get("usage", {})
    return {"answer": scrub(d.get("result", "")), "is_error": d.get("is_error"), "wall_s": round(wall, 2),
            "in_tokens": u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0),
            "out_tokens": u.get("output_tokens", 0), "usd_equiv": d.get("total_cost_usd")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("variant")
    ap.add_argument("run")
    ap.add_argument("--methods", default="none,full,bm25,vector,hybrid")
    ap.add_argument("--model", default="haiku")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--qa", default="qa/dev.jsonl")
    a = ap.parse_args()

    docs = load_docs(a.variant)
    chunks = chunk(docs)
    qas = [json.loads(l) for l in (ROOT / a.qa).open(encoding="utf-8")]
    R = Retrievers(chunks)
    full = "\n\n".join(f"## {d['file']}\n{d['text']}" for d in docs)
    out_dir = ROOT / "results" / a.run / a.variant
    out_dir.mkdir(parents=True, exist_ok=True)

    for m in a.methods.split(","):
        jobs = []
        for qa in qas:
            if m == "none":
                retrieved, prompt, system = [], prompt_for(qa, None), SYSTEM_NONE
            elif m == "full":
                retrieved = [{"doc_id": "*", "text": "(全文書)"}]  # 本文は保存しない (質問の数だけ全文が並ぶため)
                sysfile = ROOT / "work" / a.variant / "system_full.txt"
                if not sysfile.exists():
                    sysfile.write_text(SYSTEM + "\n\n# 社内資料\n" + full, encoding="utf-8")
                prompt, system = prompt_for(qa, None).replace("\n質問:", "\n# 質問\n"), f"file:{sysfile}"
            else:
                idx = getattr(R, f"by_{m}")(qa["question"], K)
                retrieved = [{"doc_id": chunks[i]["doc_id"], "text": chunks[i]["text"]} for i in idx]
                ctx = "\n\n".join(f"[{j + 1}] ({chunks[i]['file']})\n{chunks[i]['text']}" for j, i in enumerate(idx))
                prompt, system = prompt_for(qa, ctx), SYSTEM
            jobs.append((qa, retrieved, prompt, system))
        t0 = time.time()  # 検索 (上の jobs 作成) の時間は含まない。回答の時間だけ
        with ThreadPoolExecutor(a.workers) as ex:
            res = list(ex.map(lambda j: ask(a.model, j[3], j[2]), jobs))
        with (out_dir / f"{m}.jsonl").open("w", encoding="utf-8") as fp:
            for (qa, retrieved, _, _), r in zip(jobs, res):
                fp.write(json.dumps({"qa_id": qa["qa_id"], "retrieved": retrieved, **r}, ensure_ascii=False) + "\n")
        print(f"{m}: {len(jobs)} 問 {time.time() - t0:.0f} 秒", flush=True)


if __name__ == "__main__":
    main()
