# データの形式

文字コードは UTF-8。表は CSV (先頭行が列名)、1件1行のものは JSONL。日付は `YYYY-MM-DD`、期限なしは空欄。

## 1. 事実 `graph/facts.csv` (先に作る)

質問の答えになる最小の事実。文書はこの事実を満たすように書く。時点で値が変わるものは行を分ける。

| 列 | 意味 | 例 |
|---|---|---|
| fact_id | ID | F0102 |
| subject | 何について | 日当 / 国内出張 / 2級 |
| value | 値 (正規化した形) | 3500 |
| unit | 単位 | 円 |
| valid_from / valid_to | 有効期間 | 2025-04-01 / |
| source_rule | 決め方 (どの文書が優先か) | D02 別表第1、ただし D02 附則第3項が優先 |
| node_ids | 関係するノード | N_RULE_D02_T1;N_ROLE_2 |

## 2. 関係表 `graph/nodes.csv` / `graph/edges.csv` (採点と作問の専用)

グラフを使う方法には渡さない (渡した結果は「上限」の行として別に出す)。

nodes.csv: `node_id, kind, name, aliases (; 区切り), valid_from, valid_to`

| kind | 例 |
|---|---|
| Document | D02 旅費規程 |
| Article | D02 第5条、D02 附則第3項 |
| Table | D02 別表第1 |
| Dept | 人事総務部 (aliases: 人総) |
| Role | 2級 (aliases: 部長;室長;支社長) |
| System | 経費精算システム (aliases: 精算くん;EX;精算システム) |
| Form | 様式第3号 出張報告書 |
| Topic | 日当、前泊 |

edges.csv: `src, rel, dst, doc_id, valid_from, valid_to, explicit`

| rel | 意味 |
|---|---|
| REFERS_TO | 条・文書が別の条・文書を参照する |
| DEFINES / DEFINED_IN | 用語の定義 |
| OWNED_BY | 文書の所管部署 |
| APPLIES_TO | 規定が役職・部署・拠点に適用される |
| APPROVES | 役職が申請を承認する (金額の条件は facts に) |
| SUPERSEDES | 新版が旧版を置き換える |
| OVERRIDES | 附則・特例が本則・別表を上書きする |
| ALIAS_OF | 別名 |
| RENAMED_TO | 部署名の改称 |
| USES_SYSTEM | 手続きが社内システムを使う |

`explicit` = 1 は本文に「第N条を参照」のように書いてある関係、0 は読まないと分からない関係 (暗黙)。暗黙の関係を一定数入れる。

## 3. 汚れの台帳 `ledger.jsonl`

意図した食い違いと作成ミスを区別するための台帳。汚れなし版・1種類ずつの版は、この台帳から作る。

```json
{"dirt_id": "X0001", "kind": "OVR", "doc_id": "D02", "loc": {"article": "附則第3項"},
 "quote": "当分の間、同表に定める額の8割に相当する額とする",
 "related": [{"doc_id": "D02", "loc": {"article": "別表第2"}, "role": "上書きされる別表"}],
 "fact_ids": ["F0145"], "qa_ids": ["Q0031", "Q0032"],
 "rule": "附則第3項が別表第2より優先 (2025-10-01 から当分の間)",
 "clean": "別表第2の値を 8 割の額に直接書き換え、附則第3項を削る"}
```

根拠の場所は文字位置でなく **原本の中の位置 + 根拠の文字列 (quote)** で持つ。配るのは Word・Excel・PDF・ポータルの HTML だけで、テキストへの変換は使う人の仕事 (変換のしかたで文字位置が変わる)。

| 原本 | `loc` の書き方 |
|---|---|
| docx / html | `{"article": "附則第3項"}` (条・項・見出し) |
| pdf | `{"page": 2}` |
| xlsx | `{"sheet": "権限表", "cell": "F21"}` |

## 4. 質問と正解 `qa/{dev,test}.jsonl`

```json
{"qa_id": "Q0031", "split": "test",
 "question": "来月ロンドン出張なんですが、部長の宿泊料っていくらまで出ますか?",
 "asker": "P3", "as_of": "2025-11-15",
 "qtype": "multi_hop", "position": "table", "dirt": ["OVR", "TABLE", "ALIAS"],
 "answer": {"value": "20800", "unit": "円", "text": "1泊 20,800 円 (別表第2の 26,000 円の 8 割)"},
 "accepted": ["20800円", "20,800円", "2万800円"],
 "evidence": [{"doc_id": "D02", "loc": {"article": "別表第2"}, "quote": "2級 | 6,500円 | 26,000円"},
              {"doc_id": "D02", "loc": {"article": "附則第3項"}, "quote": "同表に定める額の8割に相当する額とする"}],
 "fact_ids": ["F0145"],
 "origin": "relation",
 "no_rag_correct": null}
```

| 列 | 値 |
|---|---|
| qtype | `single` 1か所 / `multi_hop` 複数か所 / `enumerate` 全部挙げる / `as_of` 時点を指定 / `unanswerable` 答えがない |
| position | `text` / `table` / `figure` / `both` |
| asker | 本人の状況で答えが変わる質問は登場人物の記号 (design/company.md)。質問文と一緒にモデルに渡す |
| as_of | 質問の基準日。モデルに渡す |
| origin | `relation` 関係表から作った / `document` 文書を読んで作った / `human` 人が書いた |
| enumerate の answer | `{"items": ["…", "…"]}` |
| unanswerable の answer | `{"unanswerable_kind": "near_topic" / "no_topic" / "old_version_only", "checked": "全文検索の語と確認日"}` |
| evidence_by_variant | 版によって根拠の文字列が変わる質問だけ、`{"clean": [...]}` のように版ごとの根拠。無ければ `evidence` を使う |
| no_rag_correct | 検索なしで正解できたか (測定後に入れる)。true の質問は結果の表で印を付ける |

## 5. 予測 (利用者が自分の方法を足すとき) `results/<method>/<corpus>/run<N>.jsonl`

```json
{"qa_id": "Q0031", "answer": "…", "retrieved": [{"doc_id": "D02", "text": "取ったチャンクの本文"}],
 "abstained": false, "latency_ms": 2300, "cost_usd": 0.0012}
```

`retrieved` は検索で取ったチャンクを順位の順に、本文ごと出す。チャンクの切り方・変換のしかたは自由で、採点は根拠の文字列 (quote) がチャンクに含まれるかで行う (空白・全角半角・表の区切りを正規化して照合)。
