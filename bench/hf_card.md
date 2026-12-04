---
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
  - split: clean
    path: corpus/clean.parquet
  - split: clean_m
    path: corpus/clean_m.parquet
  - split: clean_l
    path: corpus/clean_l.parquet
  - split: dirty
    path: corpus/dirty.parquet
  - split: dirty_m
    path: corpus/dirty_m.parquet
  - split: dirty_l
    path: corpus/dirty_l.parquet
  - split: alias
    path: corpus/alias.parquet
  - split: alias_m
    path: corpus/alias_m.parquet
  - split: alias_l
    path: corpus/alias_l.parquet
  - split: ver
    path: corpus/ver.parquet
  - split: ver_m
    path: corpus/ver_m.parquet
  - split: ver_l
    path: corpus/ver_l.parquet
  - split: table
    path: corpus/table.parquet
  - split: table_m
    path: corpus/table_m.parquet
  - split: table_l
    path: corpus/table_l.parquet
  - split: rename
    path: corpus/rename.parquet
  - split: rename_m
    path: corpus/rename_m.parquet
  - split: rename_l
    path: corpus/rename_l.parquet
  - split: dup
    path: corpus/dup.parquet
  - split: dup_m
    path: corpus/dup_m.parquet
  - split: dup_l
    path: corpus/dup_l.parquet
- config_name: qrels
  data_files:
  - split: test
    path: qrels/test.parquet
  - split: dirty
    path: qrels/dirty.parquet
  - split: clean
    path: qrels/clean.parquet
- config_name: facts
  data_files:
  - split: train
    path: graph/facts.parquet
- config_name: nodes
  data_files:
  - split: train
    path: graph/nodes.parquet
- config_name: edges
  data_files:
  - split: train
    path: graph/edges.parquet
---

# Fernlight-RAG-Bench-ja

架空企業の社内文書で RAG の弱点を診断する日本語データセット (v0.2)

Hugging Face: https://huggingface.co/datasets/kenimo49/Fernlight-RAG-Bench-ja / 紹介ページ: https://kenimoto.dev/ja/products/fernlight-rag-bench-ja/

![ファーンライト株式会社の関係表 (部署・文書・条・社内システムのつながり 176 ノード)](docs/hero.jpg)

> 「廃止済みの規程や、改定前の手順書をもとに回答する」
> 「社内だけで通じる略語・コードネーム」
> 「ドキュメント中の表に書かれているが回答できなかった」
> 「文書間で内容が矛盾している」
>
> 社内 RAG の導入記事に書かれていた困りごと (出典は [docs/survey.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/docs/survey.md))

社内文書に RAG を入れたい人が、自社の文書を外に出さずに検索の方法を比べるための日本語データセットです。
架空の会社「ファーンライト株式会社」の社内文書 74 本を、**汚れなし版**と**汚れあり版**の 2 通りに用意しました。汚れあり版には、実際の社内文書によくある汚れ (旧版と新版の食い違い、別名、旧部署名、表にしかない情報、古い FAQ の回答など) を入れてあります。同じ質問 367 問で両方を測ると、どの方法がどの汚れでどれだけ落ちるかが分かります。

[English summary](#english-summary)

## 中身

| 場所 | 中身 |
|---|---|
| `files/dirty/` | 汚れあり版の文書 74 本の原本。Word・Excel・PDF・社内ポータルのページ (HTML) |
| `files/clean/` | 汚れなし版の原本。同じ会社・同じ事実で、汚れだけを直したもの |
| `files/{alias,ver,table,rename,dup}/` | 汚れなし版に 1 種類の汚れだけを戻した版の原本 |
| `files/<版>_add/` | 規模の段 M・L で足す文書 D101〜D250 の原本 |
| config `corpus` | 原本から取り出したテキスト。split が版 (clean / dirty / alias / ver / table / rename / dup) と、その規模の段 (`dirty_m`・`dirty_l` など)。取り出し方の一例で、正解ではありません |
| config `queries` | 評価の質問。split test (401 問)・dev (24 問) |
| config `qrels` | BEIR 形式の正解の対応 (query-id, corpus-id = 文書 ID, score) |
| config `facts` / `nodes` / `edges` | 事実の表と関係表 |
| `build/src_add/` | 規模の段 M・L で足す文書 150 本 (D101〜D250) の原稿。`python3 build/make_corpus.py dirty_m` で `corpus/dirty_m/` を作る ([規模の段](#規模の段-sml)) |
| `qa/test.jsonl` | 評価の質問 401 問 (v0.1.0 の 367 問と、[#4](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/4) で足した「全部挙げる」34 問)。社員の言葉で書いた質問・基準日・質問者・正解のキー・根拠の文字列・汚れのタグ |
| `qa/dev.jsonl` | 開発用の 24 問 (見本の 10 本だけで答えられる) |
| `graph/` | 事実の表 (facts.csv 333 行) と関係表 (nodes.csv 253 / edges.csv 327)。採点と作問の専用で、グラフを使う方法の入力にはしない |
| `design/` | 会社の設定、文書ごとの汚れの割り当て、汚れの台帳 (どこに、どの汚れを、どの質問のために入れたか)、データの形式、採点の規則 |
| `bench/` | 取り出し・検索・回答・採点のコード |
| `results/` | 測定の生の結果と集計 |
| `docs/survey.md` | 汚れの種類と配分を決めるために調べた、公開されている規程 34 本と導入記事 29 本 |

文書は Word・Excel・PDF・HTML で配ります。社内文書はもともとこの形なので、テキストに直すところから RAG を作る人の仕事です。Markdown や整えたテキストは配りません。

### 質問

| 型 | 問 | 例 |
|---|---|---|
| 1か所 (single) | 146 | 「社員証忘れちゃいました。どこに言えばいいですか?」(大阪支社の人が聞くと答えが変わる) |
| 複数か所 (multi_hop) | 108 | 「来月ロンドン出張なんですが、宿泊費っていくらまで出ますか?」(別表の額と、附則の「当分の間 8 割」を組み合わせる) |
| 時点 (as_of) | 48 | 「3月末に出発した東京出張の日当、いくらで精算すればよかった?」 |
| 答えがない (unanswerable) | 50 | 近い話題は文書にあるが、答えは書かれていない |
| 全部挙げる (enumerate) | 15 + 34 | 「出張関係で、所属長の承認だけでは済まないケースを全部教えて」。v0.1.0 の 15 問に、答えが 5 項目以上・3 本以上の文書に散らばる 34 問 (Q1401〜) を足した |

質問者 (所属・役職・勤務地) と基準日を質問と一緒に渡します。正解は「回答に必ず含まれる語」のキーで規則により採点し、根拠は「文書 ID + 根拠の文字列」で持つので、チャンクの切り方が違う方法どうしでも比べられます。

### 汚れ

| 汚れ | 質問の数 | 例 |
|---|---|---|
| 紛らわしい似た文書 (NEAR) | 51 | 経営会議の議事録に載る当初案、他社向け提案書に付いた「旅費規程のサンプル」、年違いのお知らせ |
| 新旧の版 (VER) | 45 | 旧版の旅費規程の PDF、2019 年のまま残った FAQ の回答 |
| 表にしかない (TABLE) | 28 | 承認者が Excel の職務権限表にしか書いていない |
| 別名 (ALIAS) | 23 | 経費精算システム = 精算くん = EX |
| 重複・食い違い (DUP) | 13 | 精算の期限がマニュアルでは 10 日、規程では 14 日 |
| 部署名の改称 (RENAME) | 11 | 2021 年の細則が「情報システム部」のまま (2024 年に IT推進部へ改称、就業規則の附則で読み替え) |

汚れの種類と配分は、公開されている規程 34 本の調査に合わせました ([docs/survey.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/docs/survey.md))。

## 結果 (Claude Haiku、2026-12-01)

測る内容は先に [PREREGISTRATION.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/PREREGISTRATION.md) に書いて固定してから測りました。

**汚れなし → 汚れあり の正答率** (367 問、2 回とも正解した割合、[results/measure1-v2.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/results/measure1-v2.md))

| 方法 | 汚れなし | 汚れあり | 差 | 95% 区間 | p (McNemar) |
|---|---|---|---|---|---|
| ベクトル検索 (ruri-v3-310m、上位5件) | 74.7% | 67.3% | −7.4 | [−11.7, −3.0] | .001 |
| BM25 (上位5件) | 83.1% | 78.2% | −4.9 | [−8.2, −1.6] | .005 |
| BM25 + ベクトル + rerank (bge-reranker-v2-m3) | 88.6% | 86.9% | −1.6 | [−4.9, +1.9] | .43 |
| 全文書をまるごと渡す (約 8.4 万トークン) | 97.0% | 94.6% | −2.5 | [−4.9, −0.3] | .06 |
| 検索なし | | 12.5% | | | |

- 汚れで落ちたのは回答の側でした。正しい根拠が上位 5 件に入る割合は、汚れありでも下がっていません。古い版や似た文書も一緒に取ってきて、どれを信じるかで外しています (古い版の値で答えた数: ベクトル 9 → 18、rerank 1 → 9)
- 汚れを 1 種類ずつ入れると差は小さく、はっきりしたのは BM25 の新旧の版 (−4.4) だけでした。汚れは重なって初めてはっきり効きます ([results/measure2.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/results/measure2.md))
- 同じ設定を 2 回測ると、正答数は約 4 問ぶれます。1〜2 ポイントの差は読まないでください

### 規模の段 (S・M・L)

S は全文書をまるごと渡せる規模なので、文書を足して、まるごとでは入らない規模でも測りました。質問と正解は 3 段とも同じで、足した文書は根拠に入りません。足した文書の作り方は [design/scale-plan.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/design/scale-plan.md)、結果の詳細は [results/scale.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/results/scale.md)。

**汚れあり版の正答率** (Claude Haiku、2 回の平均、2026-12-03)

| 方法 | S (74 本・約 9 万字) | M (134 本・約 20 万字) | L (224 本・約 38 万字) | 1 問あたりの入力 (S → M) |
|---|---|---|---|---|
| 全文書をまるごと渡す | 97.3% | 94.0% | 入らない (約 35 万トークン) | 8.5 万 → 18.1 万トークン |
| BM25 + ベクトル + rerank | 90.7% | 86.1% | 82.4% | 約 2,700 トークン |
| BM25 | 81.3% | 74.9% | 74.5% | 約 2,700 トークン |
| ベクトル検索 | 70.2% | 62.4% | 57.9% | 約 2,500 トークン |

- まるごと渡す方法は、入る限りはいちばん強いままでした。L は Haiku の入力の上限 (20 万トークン) を超えて渡せません
- 検索する方法は、文書が増えるほど落ちます。よく聞かれる話題に別の値を持ち込む文書 (強い NEAR) に当たる質問を除いても、落ち方は大きくは変わりませんでした
- 汚れなし版でも同じ傾向です。測定 1 の表とは数え方 (2 回とも正解した割合と、2 回の平均) が違います

### 「全部挙げる」の新しい問

v0.1.0 の「全部挙げる」15 問は、上位 5 件に答えが収まる問が多く、検索する方法でもほぼ満点でした。答えが 5 項目以上 (中央値 6)・3 本以上の文書に散らばる問を 34 問足して測りました。正解の集合は足した文書があっても変わらないように範囲を決め、質問の文は Kimi が書き、正解は GPT が点検しました。作り方と結果の詳細は [results/enum.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/results/enum.md)。

**汚れあり版の正答率** (Claude Haiku、2 回の平均、2026-12-04)

| 方法 | 新しい 34 問 S | M | L | 既存の 15 問 S | 上位 5 件に根拠が全部そろう (新しい問 / 既存の問、S) |
|---|---|---|---|---|---|
| 全文書をまるごと渡す | 54.4% | 44.1% | 入らない | 96.7% | - |
| BM25 + ベクトル + rerank | 29.4% | 26.5% | 23.5% | 96.7% | 13% / 93% |
| BM25 | 16.2% | 16.2% | 11.8% | 86.7% | 7% / 87% |
| ベクトル検索 | 13.2% | 16.2% | 11.8% | 40.0% | 3% / 33% |

- 正答は、キーを全部回答に含めたときだけ正解です。一部だけ挙げた回答は、キーの再現率 (まるごと渡す方法で 0.88、hybrid で 0.71) で見られます
- 34 問なので、1 つの方法の正答率の 95% 区間は ±15 ポイントほどです。S・M・L の正答の差は言えません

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

## GitHub のコードでの使い方

```bash
pip install python-docx openpyxl beautifulsoup4 rank_bm25 fugashi unidic-lite sentence-transformers
python3 bench/extract.py dirty                 # Word・Excel・PDF・HTML からテキストを取り出す (基準の取り出し方の1つ)
python3 bench/run.py dirty myrun --qa qa/test.jsonl --methods bm25,vector,hybrid
python3 bench/score.py results/myrun/dirty --qa qa/test.jsonl

python3 build/make_corpus.py dirty_l           # 規模の段 M・L の版は <版>_m・<版>_l
python3 bench/extract.py dirty_l
```

`bench/run.py` は回答に Claude Code の `claude -p` を使います。自分の方法を測るときは、予測を `results/<名前>/<版>/<方法>.jsonl` に 1 問 1 行で書けば `bench/score.py` で採点できます。

```json
{"qa_id": "Q1001", "answer": "回答の文", "retrieved": [{"doc_id": "D13", "text": "取ってきたチャンクの本文"}]}
```

形式の詳細は [design/schema.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/design/schema.md)、採点の規則は [design/scoring.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/design/scoring.md)。

## 作り方

1. 会社の設定 (部署・役職・社内システムとその別名・沿革) と、複数の文書に出る値を先に決めました ([design/company.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/design/company.md))
2. 文書ごとに入れる汚れを割り当て、汚れの台帳に記録しながら書きました。原稿は Claude が書き、文書の間の食い違いは別のエージェントで 2 回点検して直しました (作成ミス 16 件と 15 件)
3. 汚れなし版は、台帳の「汚れなし版」の列のとおりに直して作りました
4. 質問は、文書を書いたモデルとは別系統の Kimi (kimi-k3.1-pro-highspeed) が文書ごとに作りました。根拠の文字列が本文に一字一句あることを機械で確かめました。全文書をまるごと渡して解かせた答えと食い違った質問は、汚れあり版・汚れなし版の両方で判定して直しました

## 現時点の制約

- 規模の段 M・L で足した文書は、既存の質問の根拠になりません。足した文書だけで答える質問はありません。1 種類ずつの汚れの版の M・L は作りましたが、測っていません
- 質問は 1 系統のモデル (Kimi) が作り、人が全問を読んではいません。人が書いた質問はまだありません
- 汚れの種類ごとの質問は少なく (部署名の改称は 11 問)、種類ごとの効き目は方向を見る程度です
- スキャンした PDF・画像だけの表・フォントの揺れなど、物理的な読みにくさは入れていません (ロードマップ)
- 文書・質問・正解・採点はすべて LLM と規則で作ったもので、誤りが残っている可能性があります。見つけたら issue で教えてください
- 版ごとの変更は [CHANGELOG.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/CHANGELOG.md) に記録します
- 評価データセットの作り方と、このデータで分かったこと・分からないことの読み方は、日本語の講座「[RAG評価データセットの作り方](https://kenimoto.dev/ja/learn/eval-dataset/)」にまとめています

## 用途と偏り

**向いている使い方**

- 社内文書の RAG で、検索の方法・チャンクの切り方・rerank などを比べ、どの汚れで落ちるかを見る
- 自社の文書を外に出せないときに、方法を選ぶ前の当たりを付ける
- 評価の仕組み (検索と回答を分けた採点、質問者と基準日つきの質問) の見本にする

**向いていない使い方**

- 合成の社内文書での方法の差を、自社の実際の文書での性能差として読むこと。文書の量・書き方・汚れの配分は自社と違います
- 「まるごと渡せない規模」での方法の比較 (文書は約 9 万字。[#3](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/3))
- モデルの学習データにすること (評価に使えなくなります。混入の確認用の文字列を末尾に置いています)

**偏り**

- 作る側・解く側・判定する側が 2 系統に寄っています。文書の原稿は Claude (見本 10 本は Claude Opus 5.5、残り 64 本は Claude Sonnet 5)、質問は Kimi (kimi-k3.1-pro-highspeed)、質問の誤りの判定は Claude Opus 5.5、回答は Claude Haiku 4.5 です。Claude の系統で測った数字が有利・不利に出ている可能性があります ([#1](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/1))
- 汚れの配分は公開されている規程 34 本と導入記事 29 本の調査に合わせましたが、公開される文書に偏った調査です。社内にしかない文書の汚れ方は分かっていません
- 会社は日本の IT 企業 1 社 (従業員 312 名、受託開発と自社 SaaS) だけです。業種・規模・文書の文化が違う会社の文書は入っていません
- 「全部挙げる」質問は、v0.1.0 の 15 問が易しい側に寄っていたので 34 問を足しました。足した問は 4 種類に分けていますが、種類ごとの数は 6〜13 問と少なく、方向を見る程度です ([#4](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/4)、[#10](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/10)、[results/enum.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/results/enum.md))

## 回答の条件 (測定 1・測定 2)

別のモデルや別の指示で測った数字を上の表と並べるときは、この条件との違いを書いてください。

| 項目 | 値 |
|---|---|
| 回答のモデル | Claude Haiku 4.5 (`claude-haiku-4-5-20251001`)。`bench/run.py` は `claude -p --model haiku` の別名で呼んでおり、2026-12-02 に別名がこの ID を指すことを確かめました。別名の指す先が変わると、同じコマンドで別のモデルを測ることになります |
| 呼び方 | `claude -p --model haiku --output-format json --system-prompt <指示> --tools "" --setting-sources ""` (道具なし、設定ファイルを読まない) |
| 指示 | `bench/run.py` の `SYSTEM` (検索なしは `SYSTEM_NONE`)。資料だけを根拠に答える・分からなければ「資料に記載がありません」と答える・基準日より後の文書は出ていないものとして扱う、の 3 点 |
| 質問と一緒に渡すもの | 質問者の所属・役職・勤務地、基準日、取ってきたチャンク (まるごと渡す方法は全文書) |
| チャンク | 文書ごとに 400 字ずつ、80 字重ね |
| 検索 | BM25 (fugashi)・ベクトル (cl-nagoya/ruri-v3-310m)・hybrid (両方の上位 20 件を RRF、BAAI/bge-reranker-v2-m3 で並べ替え)。どれも上位 5 件を渡す |
| 回数と正解の数え方 | 各 2 回。表は「2 回とも正解」を正解として数えた値 |
| 実行日 | 2026-12-01 |

## qrels の作り方

Hugging Face の `qrels` (BEIR 形式) は、`qa/test.jsonl` の `evidence` に書いた文書 ID を、質問ごとに関連の度合い 1 として並べたものです (`bench/build_hf.py`)。作り方からくる注意が 2 つあります ([#2](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/2))。

- 質問を作るときに根拠にした文書だけが正解です。同じ値を書いた別の文書 (例: 議事録の決定と、それを取り込んだ規程の別表) を取ってきた方法は、正しく答えても再現率が低く出ます
- 汚れあり版の根拠です。汚れなし版で根拠の文字列が無くなる質問が 83 問あります。汚れなし版の検索を採点するときは、`queries` の `evidence_clean_available` が false の質問を外すか、`evidence_clean` を使ってください (GitHub の `bench/score.py` は外しています)

v0.2.0 から、`qrels` に split `dirty` と `clean` があります。版ごとの根拠で作り、その版に根拠の無い質問は行を持ちません。split `test` は v0.1.0 と同じ形 (根拠を作った文書だけ、版を分けない) で残しています。

1 つ目の注意 (同じ値を書いた別の文書) は、v0.2.0 ではまだ直していません。候補は `bench/alt_evidence.py` で作れますが、確かめ終えていないので `dirty`・`clean` にも入れていません。確かめたものは `qa/test-alt-evidence.jsonl` に書き、次の版で `dirty`・`clean` に足します。`bench/score.py` と `bench/analyze.py` はこのファイルがあれば代わりの根拠も数え、`--no-alt` を付けると v0.1.0 と同じ採点になります。

## 引用

```bibtex
@misc{imoto2026fernlight,
  author       = {Imoto, Ken},
  title        = {Fernlight-RAG-Bench-ja: 架空企業の社内文書で RAG の弱点を診断する日本語データセット},
  year         = {2026},
  version      = {0.2.0},
  howpublished = {\url{https://github.com/kenimo49/Fernlight-RAG-Bench-ja}},
  note         = {Hugging Face: https://huggingface.co/datasets/kenimo49/Fernlight-RAG-Bench-ja}
}
```

使った版の番号を書いてください。版ごとの違いは [CHANGELOG.md](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/CHANGELOG.md) にあります。

## ロードマップ

| 版 | 中身 |
|---|---|
| v0.1 | 文書 74 本 × 汚れなし・汚れあり・1 種類ずつ、質問 367 問、測定 2 回分 |
| v0.2 (いま) | 別系統のモデルでの質問の検証と修正 (#1)、qrels の版ごとの split (#2 の前半)、規模の段 S・M・L (約 9 万字・20 万字・38 万字、#3)、「全部挙げる」質問 34 問 (#4、#10) |
| v0.3 | qrels の取りこぼし (同じ値を書いた別の文書) を確かめて足す (#2 の後半) |
| v1.0 | 人が読んで直した質問、汚れごとの質問の追加 |
| v1.x 読み込みの段 | 同じ文書のスキャン版・画像の表・透かし・フォントの揺れ。読み取りツールを比べる |

## ライセンス

- 文書・質問・関係表・台帳 (`corpus/` `qa/` `graph/` `design/` `docs/` `results/`): [CC BY 4.0](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/LICENSE-DATA)
- コード (`bench/` `build/`): [MIT](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/blob/main/LICENSE)
- ファーンライト株式会社、その人物・製品・システムはすべて架空です。実在の会社・人物とは関係ありません
- 就業規則と情報セキュリティ規程の章立ては、厚生労働省「モデル就業規則」とデジタル庁のガイドライン類 (いずれも公共データ利用規約 第1.0版) の構成を参考にしました。本文は独自に書いたものです
- 学習データ混入の確認用の文字列: `FERNLIGHT-RAG-BENCH-CANARY 7c1f3a9e-5b2d-4e8a-9f61-0d4c2b8e7a15`

## English summary

A Japanese dataset for diagnosing where RAG systems fail on messy internal company documents. It contains 74 internal documents (Word, Excel, PDF, intranet HTML) of a fictional company, "Fernlight Inc.", in a **clean** version and a **dirty** version with realistic defects: outdated and current versions side by side, aliases and in-house abbreviations, renamed departments, information only in tables, contradicting FAQs, and near-duplicate documents. The same 367 questions, written in employees' casual language, are scored on both versions, so you can see which method breaks on which defect. Defect types and their frequency follow a survey of 34 publicly available Japanese regulations and 29 published reports on in-house RAG deployments.

The documents also come in three scale tiers with the same questions: S (74 documents, ~90k characters), M (134, ~195k) and L (224, ~381k). Full-context fits up to M and stays the most accurate there; L exceeds Haiku's 200k-token input limit. Retrieval methods lose accuracy as the corpus grows (hybrid on the dirty version: 90.7% → 86.1% → 82.4%).

34 harder "list all" questions were added (answers of 5+ items spread over 3+ documents). On these, full-context answers 54% correctly and hybrid retrieval 29% (dirty, tier S), compared with 97% for both on the original 15 list-all questions; the top 5 retrieved chunks contain all the evidence for only 13% of them.

With Claude Haiku as the answerer, accuracy dropped from clean to dirty by 7.4 points for vector search (p=.001), 4.9 for BM25 (p=.005), 1.6 for BM25+vector+rerank (n.s.), and 2.5 for full-context (p=.06). Retrieval recall did not drop; the losses came from answering with outdated or near-duplicate passages.

Data: CC BY 4.0. Code: MIT. Everything about Fernlight Inc. is fictional.

Repository: https://github.com/kenimo49/Fernlight-RAG-Bench-ja
