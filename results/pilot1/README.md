# pilot1 (2026-12-01): 見本 10 本 × 開発用 24 問

- 回答: Claude Haiku (ken のサブスク、`claude -p --system-prompt … --tools "" --setting-sources ""`)、4 並列
- 検索: 素朴な切り方 (400字・80字重ね)、上位5件。bm25 = fugashi、vector = cl-nagoya/ruri-v3-310m (CPU)、hybrid = BM25+ベクトルの RRF → BAAI/bge-reranker-v2-m3
- 取り出し: bench/extract.py (Word・Excel・PDF・HTML から)
- 採点: bench/score.py (規則。失敗はすべて目で確認した)
- 開発用。公表の数字には使わない
- 見本は約1万字しかないので、まるごと渡すのが一番強いのは当然。差は規模を足したコア版で見る
