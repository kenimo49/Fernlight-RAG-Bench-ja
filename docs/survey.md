# 実物の調査: 公開されている社内規程と、社内 RAG の導入記事

汚れの種類と配分を決めるために調べたもの (確認日 2026-11-30)。規程の本文はこのデータセットに入れていない。使ったのは汚れの型と数だけ。

## 1. 公開されている規程 34 本 (18 組織) の汚れ

国立大学法人・自治体・独立行政法人など・上場企業が公開している規程を読み、汚れの型ごとに数えた。型 1〜9 は 1 文書あたり平均 6.1 型に当てはまった。

| 型 | 該当 / 34 | 割合 |
|---|---|---|
| 1 新旧の版の混在 | 21 / 34 | 62% |
| 2 施行日・適用時点が本文から離れている | 32 / 34 | 94% |
| 3 別名・略称・表記ゆれ(略称の定義) | 34 / 34 | 100% |
| 3b うち表記ゆれ(数字・句読点・呼び名) | 10 / 34 | 29% |
| 4 組織名の改称の痕跡 | 6 / 34 | 18% |
| 5 表・別表にしか無い情報 | 22 / 34 | 65% |
| 6 別ファイル・別規程への参照 | 32 / 34 | 94% |
| 7 例外・但し書き | 30 / 34 | 88% |
| 8 重複・食い違い | 3 / 34 | 9% |
| 9 定義が他所にある | 28 / 34 | 82% |
| 10 その他(下表) | 27 / 34 | 79% |


型 8 (重複・食い違い) は同じ組織の 2 文書を突き合わせたものしか数えていないので下限。

### 調べている途中で見つかった型

| 記号 | 型 | 該当 / 34 |
|---|---|---|
| A | 附則が本則・別表を上書きする(本則と別表だけ読むと答えを誤る) | 9 / 34 |
| B | 期限切れの経過規定が残る(もう効いていない読み替えが本文に並ぶ) | 3 / 34 |
| C | 改正履歴の注記が条文の間に挟まる | 15 / 34 |
| D | 条番号が動く(繰上げ・繰下げ・削除の欠番・枝番。古い引用「第N条」が別の条を指す) | 15 / 34 |
| E | 改正の一部が省略されている | 4 / 34 |
| F | 別表・様式が画像のみ(テキスト化すると中身が消える) | 3 / 34 |
| G | PDF のページ番号・ヘッダ・段組がテキストに混ざる | 7 / 34 |


### 調べた規程

| # | 組織 | 種類 | URL | 当てはまった型 |
|---|---|---|---|---|
| 1 | 京都大学 | 教職員就業規則 | https://www.kyoto-u.ac.jp/uni_int/kitei/reiki_honbun/w002RG00000901.html | 1,2,3,3b,5,6,7,9,A,C,E |
| 2 | 京都大学 | 旅費規程 | https://www.kyoto-u.ac.jp/uni_int/kitei/reiki_honbun/w002RG00000922.html | 1,2,3,3b,6,7,9,C,D,E |
| 3 | 京都大学 | 本部事務決裁等規程 | https://www.kyoto-u.ac.jp/uni_int/kitei/reiki_honbun/w002RG00000077.html | 2,3,5,6,7,9,C,E |
| 4 | 広島市 | 文書取扱規程 | https://www.city.hiroshima.lg.jp/kikaku/houki/reiki_int/reiki_honbun/r500RG00000152.html | 1,2,3,5,6,7,9,A,B,C,D,F |
| 5 | 広島市 | 職員等の旅費に関する条例 | https://www.city.hiroshima.lg.jp/kikaku/houki/reiki_int/reiki_honbun/r500RG00000261.html | 1,2,3,5,6,7,9,A,C,D |
| 6 | 広島市 | 会計管理者事務決裁規程 | https://www.city.hiroshima.lg.jp/kikaku/houki/reiki_int/reiki_honbun/r500RG00001144.html | 2,3,4,5,6,7,9,C |
| 7 | 和歌山県 | 公文書管理規程 | https://www.pref.wakayama.lg.jp/prefg/010100/reiki/reiki_honbun/k501RG00001351.html | 1,2,3,4,5,6,7,9,A,F |
| 8 | 和歌山県 | 事務決裁規程 | https://www.pref.wakayama.lg.jp/prefg/010100/reiki/reiki_honbun/k501RG00000096.html | 1,2,3,4,5,6,7,9 |
| 9 | 和歌山県 | 職員等の旅費に関する規則 | https://www.pref.wakayama.lg.jp/prefg/010100/reiki/reiki_honbun/k501RG00000251.html | 1,2,3,5,6,7,9,C |
| 10 | 山梨県 | 事務決裁規則 | https://www.pref.yamanashi.jp/somu/shigaku/reiki/reiki_honbun/a500RG00000096.html | 1,2,3,5,6,7,9,A,B,C,D |
| 11 | 山梨県 | 行政文書管理規程 | https://www.pref.yamanashi.jp/somu/shigaku/reiki/reiki_honbun/a500RG00001297.html | 1,2,3,3b,5,6,7,9,C,D,F |
| 12 | 山梨県 | 職員旅費支給規則 | https://www.pref.yamanashi.jp/somu/shigaku/reiki/reiki_honbun/a500RG00000191.html | 1,2,3,6,7,C,D |
| 13 | 京都府 | 部長及び課長専決規程 | https://www.pref.kyoto.jp/reiki/reiki_honbun/a300RG00000801.html | 1,2,3,3b,5,6,9,C,D |
| 14 | 京都府 | 旅費条例 | https://www.pref.kyoto.jp/reiki/reiki_honbun/a300RG00000227.html | 1,2,3,3b,4,5,6,7,9,A,C,D |
| 15 | 京都府(公安委員会) | 情報セキュリティ基本方針規則 | https://www.pref.kyoto.jp/reiki/reiki_honbun/a300RG00002617.html | 2,3,9 |
| 16 | 福岡市 | 事務決裁規程 | https://www.city.fukuoka.lg.jp/d1w_reiki/reiki_honbun/q003RG00000099.html | 1,2,3,4,5,6,7,9,C,D |
| 17 | 福岡市 | 情報セキュリティに関する規則 | https://www.city.fukuoka.lg.jp/d1w_reiki/reiki_honbun/q003RG00000115.html | 1,2,3,6,9,C,D |
| 18 | 福岡市 | 職員等旅費支給条例 | https://www.city.fukuoka.lg.jp/d1w_reiki/reiki_honbun/q003RG00000267.html | 1,2,3,5,6,7,9,A,B,C,D |
| 19 | JICA | 文書決裁に関する規程 | https://www.jica.go.jp/joureikun/act/print/print110000021.html | 2,3,5,6,7,9,D |
| 20 | JICA | 法人文書管理細則 | https://www.jica.go.jp/joureikun/act/print/print110000016.html | 2,3,5,6,7,9,D |
| 21 | JICA | 公印及び電子証明書管理規程 | https://www.jica.go.jp/joureikun/act/110000022.html | 1,2,3,4,5,6,7,9 |
| 22 | 製品評価技術基盤機構(NITE) | 情報セキュリティ管理規程(第16版) | https://www.nite.go.jp/data/000071735.pdf | 2,3,3b,6,7,9,G |
| 23 | NITE | 情報セキュリティ対策基準(第12版) | https://www.nite.go.jp/data/000071734.pdf | 2,3,6,7,9,G |
| 24 | 年金積立金管理運用独立行政法人(GPIF) | 情報セキュリティ管理規程(2026-04版) | https://www.gpif.go.jp/info/security_management_202604.pdf | 1,2,3,3b,6,8,9 |
| 25 | 労働政策研究・研修機構(JIL) | 法人文書管理規程 | https://www.jil.go.jp/johokokai/documents/kitei/bunshokanri.pdf | 2,3,3b,5,6,7,9 |
| 26 | 国立公文書館 | 保有個人情報管理規程 | https://www.archives.go.jp/information/pdf/kanrikitei.pdf | 2,3,6,7,9 |
| 27 | 物質・材料研究機構(NIMS) | 決裁権限規程 | https://www.nims.go.jp/nims/disclosure/qqllln0000005rhz-att/qqllln0000005s6c.pdf | 2,3,5,7,9,G |
| 28 | 筑波大学 | 本部等職員就業規則 | https://www.tsukuba.ac.jp/images/pdf/2005hks07.pdf | 1,2,3,5,6,7,8,A,D |
| 29 | 筑波大学 | 附属学校職員就業規則 | https://www.tsukuba.ac.jp/images/pdf/2005hks17.pdf | 1,2,3,5,6,7,8,A,D |
| 30 | 電気通信大学 | 旅費規程 | https://www.uec.ac.jp/about/basicinfo/rule/pdf/2004B061.pdf | 1,2,3,3b,6,7,9 |
| 31 | 東京学芸大学 | 旅費規則 一部改正 新旧対照表 | https://www2.u-gakugei.ac.jp/~houkis/r8sok8.pdf | 1,2,3,3b,5,6,7,9,E,G |
| 32 | 日本電気(NEC) | 株式取扱規則 | https://group.nec/assets/global/ja/about/ir/stock/regulations/pdf/share-handling-regulations.pdf | 3,6,7,G |
| 33 | 水戸証券 | 株式取扱規則 | https://www.mito.co.jp/corporate/ir/pdf/kabushikitoriatsukaikisoku_2022.pdf | 2,3,6,7,G |
| 34 | アサヒペン | コーポレートガバナンス基本方針 | https://www.asahipen.jp/company/pdf/corporate-governance.pdf | 3,6,7,G |


## 2. 社内 RAG の導入記事 29 本の困りごと

日本の企業のテックブログ・登壇資料など 29 本 (日本語 26、英語 3) から、RAG がうまく答えられなかった例を集めて型に分けた。1 記事が複数の型に入る。※ は運用の困りごとで、このデータセットの範囲外。

| 区分 | 型 | 記事数 |
|---|---|---|
| 文書側 | 別名・略語・表記ゆれ | 13 |
| 文書側 | ファイル形式 | 10 |
| 文書側 | (新) 答えが文書に無い | 4 |
| 文書側 | 新旧の版の混在 | 4 |
| 文書側 | 紛らわしい似た文書 | 3 |
| 文書側 | (新) 図・画像にしか無い | 3 |
| 文書側 | (新) チャンクで分断 | 4 |
| 文書側 | 表・別表にしか無い | 2 |
| 文書側 | 重複・食い違い | 2 |
| 文書側 | (新) 文書の格の区別 | 2 |
| 文書側 | 施行日・時点 | 1 |
| 文書側 | 別文書への参照 | 1 |
| 文書側 | 例外・但し書き | 1 |
| 文書側 | 部署名の改称 | 0 |
| 質問側 | 曖昧・口語・前提の省略 | 7 |
| 質問側 | 答えがない (答えたかどうか) | 4 |
| 質問側 | 個人の状況に依存 | 2 |
| 質問側 | 全部挙げる | 2 |
| 質問側 | 複数か所をつなぐ | 3 |
| 質問側 | 時点を指定 | 2 |
| 質問側 | 1か所 | 2 |
| 質問側 | (新) 業務判断を求める | 1 |
| 運用側 ※ | 更新の遅れ・メンテ | 7 |
| 運用側 ※ | 評価のしかた | 6 |
| 運用側 ※ | 期待値・使われ方 | 5 |
| 運用側 ※ | 根拠が示されない | 3 |
| 運用側 ※ | 権限 | 2 |
| 運用側 ※ | 費用 | 1 |


### 困りごとの言い回し (原文)

1. 「廃止済みの規程や、改定前の手順書をもとに回答する」— はてなベース #24 https://hatenabase.jp/?p=26190
2. 「社内だけで通じる略語・コードネーム」— クラスメソッド #6 https://dev.classmethod.jp/articles/enterprise-rag-evaluation-design/
3. 「文書間で内容が矛盾している」— クラスメソッド #6 (同上)
4. 「ドキュメント中の表に書かれているが回答できなかった」— クラスメソッド #1 https://dev.classmethod.jp/articles/improve-work-efficiency-with-generateive-ai-chatbot-using-rag/
5. 「ドキュメント中の画像で説明されているが回答できていなかった」— クラスメソッド #1 (同上)
6. 「答えが存在しない質問」— クラスメソッド #6 (同上)
7. 「しかるべき場所の文書を参照」とだけ答える — アクセンチュア #10 https://zenn.dev/acntechjp/articles/4057cf3c1f9777
8. 「前提が省略された質問」— アイアクト #19 https://speakerdeck.com/segavvy/ragnosabisuworirisusite-1nian-gajing-timasita
9. 「代表的なケースだけ答えた」— LayerX #21 https://speakerdeck.com/yosukeyoshida/slides
10. 製品Aの手順を聞いたら製品Bの手順が混ざる (「製品Aの起動手順を教えて」) — クラスメソッド #4 https://speakerdeck.com/yamahiro/shi-li-deshao-jie-sururagdao-ru-shi-nozhi-jian-tojing-du-xiang-shang-nokan-suo


### 調べた記事

| # | 会社 | 公開日 | URL |
|---|---|---|---|
| 1 | クラスメソッド | 2023-09-22 | https://dev.classmethod.jp/articles/improve-work-efficiency-with-generateive-ai-chatbot-using-rag/ |
| 2 | クラスメソッド | 2024-03-28 | https://dev.classmethod.jp/articles/rag-with-reranking-analysis/ |
| 3 | クラスメソッド | 2023-09-01 | https://dev.classmethod.jp/articles/qa-with-google-cloud-enterprise-search-and-retrieve-read-compose-rag/ |
| 4 | クラスメソッド | 2024-04-30 | https://speakerdeck.com/yamahiro/shi-li-deshao-jie-sururagdao-ru-shi-nozhi-jian-tojing-du-xiang-shang-nokan-suo |
| 5 | クラスメソッド | 2024-02-06 | https://dev.classmethod.jp/articles/rag-knowledge-on-real-projects/ |
| 6 | クラスメソッド | 2026-06-01 | https://dev.classmethod.jp/articles/enterprise-rag-evaluation-design/ |
| 7 | MOTEX | 2024-12-13 | https://speakerdeck.com/tosuri13/ragnojing-du-gaquan-ran-shang-garanai-aosswoshi-tutashe-nei-ragkai-fa-nofan-sheng |
| 8 | 虎の穴ラボ | 2024-11-21 | https://speakerdeck.com/toranoana/she-nei-tiyatutoheragdao-ru-sitahua-tech-talk-number-2 |
| 9 |  | 2026-02-26 | https://speakerdeck.com/oharu121/she-nei-gui-cheng-ragnojing-du-wo73-dot-3-percent-100-percent-nigai-shan-sitahua |
| 10 | アクセンチュア | 2024-06-25 | https://zenn.dev/acntechjp/articles/4057cf3c1f9777 |
| 11 |  | 2025-12-14 | https://zenn.dev/ugkd/articles/c20d82b09cc8fa |
| 12 | 三菱電機デジタルイノベーション | 2025 (Vol.99 No.5) | https://www.giho.mitsubishielectric.co.jp/giho/pdf/2025/2505108.pdf |
| 13 | 三菱重工業 | 2025-03 | https://anlp.jp/proceedings/annual_meeting/2025/pdf_dir/C5-3.pdf |
| 14 | Wright Flyer Studios | 2025-10-17 | https://speakerdeck.com/gree_tech/an-kushou-qing-nixian-chang-fa-ji-cun-zi-chan-wosheng-kasuslackxaijian-suo-botnozuo-rifang |
| 15 | STORES | 記載なし | https://speakerdeck.com/player/77d173e332c546109acefbe05f147e06 |
| 16 | NTTテクノクロス | 2025-09 | https://atmarkit.itmedia.co.jp/ait/articles/2509/10/news008.html |
| 17 | 鉄建建設 | 2026-10-30 | https://atmarkit.itmedia.co.jp/ait/spv/2610/30/news028.html |
| 18 | 助太刀 | 2024-07-11 | https://speakerdeck.com/player/5a4eced5fc1d4fc788be2b9f37e163d4 |
| 19 | アイアクト | 2024-05-30 | https://speakerdeck.com/segavvy/ragnosabisuworirisusite-1nian-gajing-timasita |
| 20 | アイアクト | 2024-07-25 | https://speakerdeck.com/player/823b49a8f3a54daeabc9b00a92c1dd2c |
| 21 | LayerX | 2026-11 | https://speakerdeck.com/yosukeyoshida/slides |
| 22 | Nishika | 2024-10-25 | https://zenn.dev/team_nishika/articles/4ac011b5663747 |
| 23 | 大阪府 都市整備部 | 2026 (5/13 時点の集計) | https://www.kkr.mlit.go.jp/plan/happyou/thesises/rjb68j0000023mo7-att/a1786339850628.pdf |
| 24 | はてなベース編集部 | 2026-09-07 | https://hatenabase.jp/?p=26190 |
| 25 | Yoom | 2026-07-22 | https://lp.yoom.fun/blog-posts/5-ways-to-build-internal-inquiry-bots-results-of-testing-with-internal-regulations |
| 26 | マネーフォワード Admina | 2026 | https://admina.moneyforward.com/jp/blog/internal-chatbot-failure-strategy |
| 27 | IBM | 2024-10 | https://arxiv.org/html/2410.12812v1 |
| 28 | NVIDIA | 2024-07 | https://arxiv.org/html/2407.07858v1 |
| 29 | Amazon の BI エンジニア個人 | 2026-03-18 | https://hackernoon.com/i-built-a-rag-system-for-our-analytics-team-it-worked-great-until-we-added-real-data |
