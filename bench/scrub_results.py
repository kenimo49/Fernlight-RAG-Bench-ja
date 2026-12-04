"""測定結果 (results/**/*.jsonl) の答えからメールアドレスと作業ディレクトリを伏せる (bench/run.py の scrub と同じ)。

使い方: SCRUB_EXTRA=<伏せる語,...> python3 bench/scrub_results.py results/scale-run1 [...]
bench/run.py が伏せるようになる前に測った結果に使う。変えた行の数を出す
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import scrub  # noqa: E402

for root in sys.argv[1:]:
    for p in sorted(Path(root).rglob("*.jsonl")):
        lines = p.read_text(encoding="utf-8").splitlines()
        out, n = [], 0
        for line in lines:
            r = json.loads(line)
            for k in ("answer", "error"):
                if isinstance(r.get(k), str) and scrub(r[k]) != r[k]:
                    r[k] = scrub(r[k])
                    n += 1
            out.append(json.dumps(r, ensure_ascii=False) if n else line)
        if n:
            p.write_text("\n".join(json.dumps(json.loads(l), ensure_ascii=False) for l in out) + "\n", encoding="utf-8")
            print(p, n)
