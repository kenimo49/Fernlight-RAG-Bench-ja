"""run_local.py の回答の副の採点。規則の採点 (score.py) は正解のキーの文字列で見るので、翻訳をはさむ構成では
「意味は合っているのに和訳で言い回しが変わって落ちる」が混ざる。それを分けるため、同じ判定役 (Claude Haiku、サブスク) に
正解の答えと回答を比べさせる。文書は渡さない (正解の答えと根拠の箇所だけ)。英語の回答 (answer_en) も同じ判定役で見る。

使い方: python3 bench/judge_tt.py results/tt-main/dirty --qa qa/test.jsonl [--arms A1,A2,B,C,D] [--workers 6]
出力: <dir>/judge/<arm>.jsonl (field = answer か answer_en)
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge_answers import gold_block  # noqa: E402
from run import scrub  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

SYSTEM = ("あなたは社内問い合わせ回答の採点者です。質問・用意した正解・回答を見て、回答が正解と同じ結論を述べているかを判定します。"
          "回答は日本語か英語です。言語・言い回し・詳しさの違いは問いません。"
          "正解に含むべき値 (金額・日数・部署・可否など) が回答に無い、別の値を答えている、古い版の値を正しいものとして述べている場合は不正解です。"
          "正解が「資料に記載がない」のときは、回答が答えられないと断っていれば正解、何か値を答えていれば不正解です。"
          "次の JSON だけを返してください: {\"verdict\": \"correct\" または \"incorrect\", \"reason\": \"30字以内\"}")


def judge(qa, answer):
    prompt = f"# 質問\n{qa['question']}\n(基準日 {qa['as_of']})\n\n# 用意した正解\n{gold_block(qa)}\n\n# 回答\n{answer}"
    for _ in range(3):
        r = subprocess.run(["claude", "-p", "--model", "haiku", "--output-format", "json", "--system-prompt", SYSTEM,
                            "--tools", "", "--setting-sources", ""],
                           input=prompt, capture_output=True, text=True, timeout=300, cwd=tempfile.gettempdir())
        try:
            res = json.loads(r.stdout).get("result", "")
            m = re.search(r"\{.*\}", res, re.S)
            v = json.loads(m.group(0))
            if v.get("verdict") in ("correct", "incorrect"):
                return {"verdict": v["verdict"], "reason": scrub(str(v.get("reason", "")))}
        except (json.JSONDecodeError, AttributeError):
            continue
    return {"verdict": "error", "reason": ""}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--qa", default="qa/test.jsonl")
    ap.add_argument("--arms", default="A1,A2,B,C,D")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    qas = {json.loads(l)["qa_id"]: json.loads(l) for l in (ROOT / a.qa).open(encoding="utf-8")}
    out = Path(a.dir) / "judge"
    out.mkdir(exist_ok=True)
    for arm in a.arms.split(","):
        recs = [json.loads(l) for l in (Path(a.dir) / f"{arm}.jsonl").open(encoding="utf-8")]
        jobs = [(r["qa_id"], f, r[f]) for r in recs if r["qa_id"] in qas for f in ("answer", "answer_en") if f in r]
        with ThreadPoolExecutor(a.workers) as ex:
            res = list(ex.map(lambda j: judge(qas[j[0]], j[2]), jobs))
        with (out / f"{arm}.jsonl").open("w", encoding="utf-8") as fp:
            for (qid, f, _), v in zip(jobs, res):
                fp.write(json.dumps({"qa_id": qid, "field": f, **v}, ensure_ascii=False) + "\n")
        n = {f: [v["verdict"] for (_, ff, _), v in zip(jobs, res) if ff == f] for f in ("answer", "answer_en")}
        print(arm, {f: f"{x.count('correct')}/{len(x)} (error {x.count('error')})" for f, x in n.items() if x}, flush=True)


if __name__ == "__main__":
    main()
