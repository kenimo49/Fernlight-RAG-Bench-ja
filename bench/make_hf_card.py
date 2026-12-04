"""README.md から Hugging Face のデータセットカード (bench/hf_card.md) を作る。

- 先頭に YAML (license・language・configs など) を付ける
- 中身の表の場所を HF の repo の構成 (files/<版>/、config) に読み替える
- 「使い方」の前に HF での読み込み方を差し込む
- 文書へのリンクは HF では切れるので GitHub の絶対 URL に置き換える。画像は HF の repo に同梱して相対パスのまま
使い方: python3 bench/make_hf_card.py → python3 bench/build_hf.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GH = "https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/"

YAML = """---
license: cc-by-4.0
language:
- ja
pretty_name: Fernlight-RAG-Bench-ja
size_categories:
- n<1K
task_categories:
- question-answering
- text-retrieval
tags:
- rag
- retrieval-augmented-generation
- benchmark
- enterprise-documents
- synthetic
configs:
- config_name: queries
  default: true
  data_files:
  - split: test
    path: queries/test.parquet
  - split: dev
    path: queries/dev.parquet
- config_name: corpus
  data_files:
""" + "".join(f"  - split: {v}\n    path: corpus/{v}.parquet\n" for v in ["clean", "dirty", "alias", "ver", "table", "rename", "dup"] for v in (v, v + "_m", v + "_l")) + """- config_name: qrels
  data_files:
  - split: test
    path: qrels/test.parquet
  - split: dirty
    path: qrels/dirty.parquet
  - split: clean
    path: qrels/clean.parquet
""" + "".join(f"- config_name: {n}\n  data_files:\n  - split: train\n    path: graph/{n}.parquet\n" for n in ["facts", "nodes", "edges"]) + "---\n"

HF_USE = """
## Hugging Face での読み込み

```python
from datasets import load_dataset
q = load_dataset("kenimo49/Fernlight-RAG-Bench-ja", "queries", split="test")
corpus = load_dataset("kenimo49/Fernlight-RAG-Bench-ja", "corpus", split="dirty")   # clean / dirty / alias / ver / table / rename / dup
corpus_l = load_dataset("kenimo49/Fernlight-RAG-Bench-ja", "corpus", split="dirty_l")  # 規模の段: <版>_m (約20万字)・<版>_l (約40万字)
qrels = load_dataset("kenimo49/Fernlight-RAG-Bench-ja", "qrels", split="test")
```

原本 (Word・Excel・PDF・HTML) は `files/<版>/` にあります。規模の段で足す文書 D101〜D250 の原本は `files/<版>_add/` にあり、M は `files/<版>/` と D101〜D160、L は `files/<版>/` と全部です。M・L の採点も同じ質問・同じ qrels (足した文書は根拠に入らない) を使います。採点のコードと測定の結果は GitHub にあります: https://github.com/kenimo49/Fernlight-RAG-Bench-ja

`queries` の主な列: `question` (社員の言葉の質問)、`asker_profile` (質問者の所属・役職・勤務地。答えが変わる質問がある)、`as_of` (基準日)、`qtype`、`dirt` (汚れのタグ)、`answer_keys` (回答に必ず含まれる語。各グループのどれか 1 つ)、`stale_keys` (古い版などの誤りの値)、`evidence` (文書 ID と根拠の文字列)、`evidence_clean` (汚れなし版の根拠。`evidence_clean_available` が false の質問は汚れなし版で根拠の文字列が変わる)。
"""

ROWS = [
    ("| `corpus/dirty/files/` | 汚れあり版の文書 74 本。Word・Excel・PDF・社内ポータルのページ (HTML) |",
     "| `files/dirty/` | 汚れあり版の文書 74 本の原本。Word・Excel・PDF・社内ポータルのページ (HTML) |"),
    ("| `corpus/clean/files/` | 汚れなし版。同じ会社・同じ事実で、汚れだけを直したもの |",
     "| `files/clean/` | 汚れなし版の原本。同じ会社・同じ事実で、汚れだけを直したもの |"),
    ("| `corpus/{alias,ver,table,rename,dup}/files/` | 汚れなし版に 1 種類の汚れだけを戻した版 |",
     "| `files/{alias,ver,table,rename,dup}/` | 汚れなし版に 1 種類の汚れだけを戻した版の原本 |\n"
     "| `files/<版>_add/` | 規模の段 M・L で足す文書 D101〜D250 の原本 |\n"
     "| config `corpus` | 原本から取り出したテキスト。split が版 (clean / dirty / alias / ver / table / rename / dup) と、その規模の段 (`dirty_m`・`dirty_l` など)。取り出し方の一例で、正解ではありません |\n"
     "| config `queries` | 評価の質問。split test (367 問)・dev (24 問) |\n"
     "| config `qrels` | BEIR 形式の正解の対応 (query-id, corpus-id = 文書 ID, score) |\n"
     "| config `facts` / `nodes` / `edges` | 事実の表と関係表 |"),
]


def main():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for a, b in ROWS:
        if a not in readme:
            raise SystemExit(f"README の表の行が見つからない: {a[:40]}")
        readme = readme.replace(a, b)
    readme = readme.replace("\n## 使い方", HF_USE + "\n## GitHub のコードでの使い方", 1)
    # 画像 (![..](path)) は相対のまま、それ以外の相対リンクは GitHub の絶対 URL に
    readme = re.sub(r"(?<!!)\[([^\]]*)\]\((?!https?://|#)([^)]+)\)", lambda m: f"[{m.group(1)}]({GH}{m.group(2)})", readme)
    (ROOT / "bench" / "hf_card.md").write_text(YAML + "\n" + readme, encoding="utf-8")
    print("bench/hf_card.md")


if __name__ == "__main__":
    main()
