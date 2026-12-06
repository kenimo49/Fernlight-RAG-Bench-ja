# 変更履歴

## 未公開

- 小さいローカルモデルと翻訳をはさむ構成の測定を足した (`bench/run_local.py`、[results/translate-test.md](results/translate-test.md))。データは変えていない

## v0.2.0 (2026-12-04)

v0.1.0 のあとに見つかった誤りを直し、規模の段と「全部挙げる」質問を足した。GitHub と Hugging Face で同じ版。

- 中身: 文書 1 本 (D39) と質問 3 問の正解を直した (#1)。規模の段 M・L を足した (#3)。質問は 367 問 → 401 問 (#4)。qrels に版ごとの split `dirty`・`clean` を足した (#2 の前半)。関係表は v0.1.0 から変えていない。split `qrels/test` は v0.1.0 の作り方のまま、Q1293 の根拠を 1 か所足した分だけ変わる
- 入れていないもの: 同じ値を書いた別の文書の qrels (#2 の後半、候補を確かめてから次の版で)、1 種類ずつの汚れの版の M・L の測定、「全部挙げる」の問の追加 (34 問のまま)
- `qa/test.jsonl` の sha256 は `f8fbd5b4…` (401 問)


- README に「用途と偏り」「回答の条件」「qrels の作り方」「引用 (BibTeX)」の節を足した。Hugging Face のカードにも同じ節が入る
- 事前登録に、消えた commit と質問の sha256 の対応を追記した
- この変更履歴を作った
- qrels の取りこぼしと版の区別 ([#2](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/2)): qrels に split `dirty`・`clean` を足す仕組みを入れた (`test` は v0.1.0 のまま)。同じ事実を書いた別の箇所の候補を作る `bench/alt_evidence.py` を足し、採点が代わりの根拠も数えるようにした (`--no-alt` で v0.1.0 の採点)。候補 901 件 (180 問) の確認は #1 の仕組みで行う
- 質問の検証を Claude 以外の系統でも行った ([#1](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/1))。Kimi (kimi-k3.1-pro) に全文書をまるごと渡して全問を解かせ (`bench/solve_full.py`、`results/check_kimi/`)、Haiku・Kimi のどちらかが正解と食い違った問、v0.1.0 で「キーが狭いだけ」とした問、全モデルが一致した問から無作為に 30 問を、GPT (gpt-6.2-sol) が判定した (`bench/judge_answers.py`、`bench/judge/`、`results/judge_gpt/`)。汚れあり版 86 問・汚れなし版 77 問。同じ問を Kimi も判定した (`results/judge_kimi/`)
  - 回答の判定の一致は 83% (κ=0.62)。正解の判定は 84% (κ=0.07) で、質問を作った Kimi は 163 問中 162 問を「正しい」とし、確かめ役にならなかった
  - 「50 問を人が判定して一致率を出す」は、判定役 2 人の一致率と食い違いの人による裁定に置き換えた。理由は `design/scoring.md` の追記
  - GPT が「2 通りに読める」とした 19 問のうち 17 問は、正解が「資料に記載がない」の問で、中身は正しいと判定されていた。判定の指示の定義の誤りだったので、`bench/judge/prompt.md` を直した (この 17 問は直していない。残りの 2 問は Q1061 と Q1293)
- D39 (福岡支社 支社内ルール) 第12条を「このルールに定めのない事項**及びこのルールと本社の各規程の定めが異なる事項**は、本社の各規程による」に直した (全版)。汚れあり版の在宅勤務の上限 (支社内ルールの週2日と就業規則の週3日) は、文書の中に優先の根拠が無く、週2日とも読めた。Q1061・Q1116・Q1191〜Q1195 に効く
- 質問の正解を直した (`qa/test.jsonl` の sha256 は `faef2700…` に変わった)
  - Q1293: 設定が未完了なら原則つなげないが、海外出張中など初回設定が難しい事情があり許可を得れば 2024年12月31日まで旧VPN に接続できる例外 (D59) を正解に入れた。キーに「12月31日」を足した
  - Q1002・Q1034: 説明文が汚れあり版の文書を前提にしていたので、どちらの版でも成り立つ書き方にした。キーは変えていない
- 測定 1 を測り直した ([results/measure1-v3.md](results/measure1-v3.md))。修正が効く 8 問だけを同じ条件で解き直し、残りは v2 の回答を使った。主な結論は変わらず、変わったのは汚れあり版の hybrid (86.9% → 87.5%) だけ
- 規模の段 M・L を足した ([#3](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/3))。文書 150 本 (D101〜D250) を 7 版すべてで足し、M (134 本・約 20 万字) と L (224 本・約 38 万字) にした。既存の文書・質問・正解は変えていない。足した文書は既存の 367 問との突き合わせ (`bench/check_add.py`) と Opus の点検を通した。原稿は `build/src_add/`、作り方は `design/scale-plan.md`、版は `python3 build/make_corpus.py dirty_m` で作る (`corpus/*_m`・`*_l` は git に入れない)。Hugging Face では config `corpus` の split `<版>_m`・`<版>_l` と、足した文書の原本 `files/<版>_add/` で配る 
  - S・M・L を同じ日に 5 方法 × 汚れあり・なし × 2 回測った ([results/scale.md](results/scale.md))。まるごと渡す方法は M まで入り、いちばん強いまま (汚れあり版 97.3% → 94.0%)。L は約 35 万トークンで Haiku の上限を超える。検索する方法は文書が増えるほど落ちる (hybrid 90.7% → 86.1% → 82.4%)
  - 足した文書のうち、よく聞かれる話題に別の値を持ち込むもの (強い NEAR、24 本・96 問) を `design/strong-near.tsv` に挙げ、その質問を除いた正答率も出す (`bench/analyze_scale.py`)
  - `bench/run.py` が回答のメールアドレスと作業ディレクトリを伏せるようにした。`claude -p` はアカウントのメールアドレスと作業ディレクトリをモデルに渡し、検索なしの回答に出ることがある。既存の結果には `bench/scrub_results.py` を使う
- 「全部挙げる」質問を 34 問足した ([#4](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/4))。`qa/test.jsonl` は 367 問 → 401 問 (Q1401〜Q1448 のうち 34 番号。既存の 367 問は変えていない)。答えが 5 項目以上・S の 3 本以上の文書に散らばり、足した文書 (D101〜D250) があっても変わらない集合を Claude が関係表と文書から選び (`qa/enum-candidates.jsonl`)、質問の文とキーを Kimi が書き (`bench/gen_enum.py`、`qa/gen_enum/`)、GPT が 3 回点検した (`results/judge_gpt_enum*/`)。点検を受けた直しは `qa/enum-edits.json`、落とした 14 組は `qa/rejected-enum.jsonl`。S・M・L で測った結果は [results/enum.md](results/enum.md) (`bench/analyze_enum.py`)
  - 採点に、キーの再現率 (`key_recall`) と、挙げてはいけない値を挙げたか (`extra`) を足した。正答の規則は変えていない。`design/scoring.md` の enumerate の行を、適合率・再現率・F1 からこの 2 つに置き換えた
  - `bench/analyze.py`・`bench/analyze_ablation.py` は、回答のある問だけで数えるようにした (既存の測定の数字は変わらない)
- 「全部挙げる」34 問の種類を 7 つから 4 つにまとめた ([#10](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/10))。どれも 5 問以上 (承認・条件 13、システム・手続き 8、期限・金額・改正・例外 7、部署・拠点 6) になる。`qa/test.jsonl`・`qa/test-enum.jsonl` の `enum.category` をまとめた種類にし、元の 7 種類は `enum.category_fine` に残した (`qa/enum-candidates.jsonl` は作ったときの記録なので変えていない)。質問・正解・根拠は変えていないが、`qa/test.jsonl` の sha256 は変わる。測り直しはせず、[results/enum.md](results/enum.md) の種類ごとの表を同じ回答から集計し直し、汚れなし版の表も足した (`bench/analyze_enum.py`)

## v0.1.0 (2026-12-02)

最初の公開。

- 文書 74 本 (Word・Excel・PDF・社内ポータルの HTML) を、汚れなし版・汚れあり版と、汚れを 1 種類ずつ戻した版 5 つ (alias・ver・table・rename・dup) で配布
- 評価の質問 367 問 (`qa/test.jsonl`、sha256 `79e507f0…`) と開発用の 24 問 (`qa/dev.jsonl`)
- 関係表 (ノード 253・関係 327) と事実の表 (333 行)
- 測定 1 (汚れなし → 汚れあり、5 方法 × 2 回) と測定 2 (汚れを 1 種類ずつ) の結果。回答は Claude Haiku
- Hugging Face で配布 (BEIR 形式の corpus・queries・qrels と原本のファイル)

### 公開前の経緯

- 質問は Kimi (kimi-k3.1-pro-highspeed) で 369 問を作り、全文書をまるごと渡した解答との食い違いを判定して 367 問にした
- 測定 1 のあと、汚れなし版での判定で質問を直し、測定 1 を測り直した。事前登録の版と sha256 の対応は [PREREGISTRATION.md](PREREGISTRATION.md) の末尾の追記
- 公開前に履歴を書き直したため、事前登録に書いた commit c99b0ba は残っていない。同じ原稿の版は d7140ee

### わかっている問題 (次の版で直す)

- 質問の検証が Claude と Kimi の系統に閉じている ([#1](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/1))
- qrels が同じ値を書いた別の文書を取りこぼす、汚れなし版で根拠の無い 83 問が qrels で区別されない ([#2](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/2))
- 全文書をまるごと渡せる規模で、まるごと渡す方法がいちばん強い ([#3](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/3))
- 「全部挙げる」質問が 15 問で、易しい ([#4](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/4))
