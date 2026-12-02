# 変更履歴

## 未公開 (main)

データ (文書・質問・関係表・qrels) は v0.1.0 から変えていない。説明だけを足した。

- README に「用途と偏り」「回答の条件」「qrels の作り方」「引用 (BibTeX)」の節を足した。Hugging Face のカードにも同じ節が入る
- 事前登録に、消えた commit と質問の sha256 の対応を追記した
- この変更履歴を作った
- qrels の取りこぼしと版の区別 ([#2](https://github.com/kenimo49/Fernlight-RAG-Bench-ja/issues/2)): qrels に split `dirty`・`clean` を足す仕組みを入れた (`test` は v0.1.0 のまま)。同じ事実を書いた別の箇所の候補を作る `bench/alt_evidence.py` を足し、採点が代わりの根拠も数えるようにした (`--no-alt` で v0.1.0 の採点)。候補 901 件 (180 問) の確認は #1 の仕組みで行う。公開済みのデータはまだ作り直していない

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
