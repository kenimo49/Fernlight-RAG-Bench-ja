# (仮) 架空企業の社内文書で RAG の弱点を診断するデータセット

作業中 (非公開)。

- `design/` 会社の設定・文書の一覧と汚れの割り当て・データの形式・採点の規則・名前の確認
- `graph/facts.csv` 質問の答えになる事実 (先に作る)
- `corpus/dirty/files/` 汚れあり版の文書 10 本 (配る形: Word・Excel・PDF・社内ポータルの HTML)
- `graph/` 事実 (facts.csv)・関係表 (nodes.csv / edges.csv)。採点と作問の専用
- `build/src/` 文書を作るための原稿 (配らない)、`build/make_corpus.py` 原稿から配る形を作る

すべて架空の会社・人物・製品。
