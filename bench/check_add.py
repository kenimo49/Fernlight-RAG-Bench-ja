"""規模の段 (issue #3) で足した文書が、既存の質問の正解を変えていないかを人が確かめるための洗い出し。

足した文書 (build/render_add.py が書き出した work/add/<版>/Dxxx.md、7 つの版の全部) の行を、
qa/test.jsonl の 367 問ごとに次の 4 つで照らし、話題が近いものだけを文脈つきで出す。

  KEY    正解のキー (answer.keys の言い換えのどれか) を含む行
  STALE  古い値のキー (answer.stale) を含む行
  QUOTE  根拠の文字列 (evidence.quote) の言い回しをほぼ含み、質問の話題も近い行 (同じ事実の書き直し = 根拠の取り合いになる)
  UNANS  答えがない質問 (unanswerable) と話題が近い行 (足した文書が答えを与えていないか)。
         質問にだけあって根拠に無い語 (答えの手がかり) を含む行か、話題がかなり近い行
  UNANS? 話題がやや近く、数字を含む行 (答えは数・日付のことが多い)。一覧だけ出す

キーの照合は bench/alt_evidence.py の contains() と同じく、数字で始まる・終わるキーは前後が数字でないときだけ一致にする。
キーは「所属長」「2級」のように短く、どこにでも出るので、質問の文との話題の近さで絞る。既存の文書の 8 本以上に出る
ありふれたキー (所属長・人事総務部・精算くん など) は、話題がかなり近い (0.5 以上) ときだけ出す。
近さ = 質問の文の 2 文字の組 (漢字・カタカナ・英数字が続くもの) のうち、その行と前後 1 行にあるものの重みの割合。
UNANS だけは、根拠の文字列 (近い話題の箇所) をまとめたものとの近さから 0.15 を引いた値も使い、大きいほうをとる。
重みは、既存の文書と足した文書の全行での出現の少なさ (idf)。

結果は (質問, 種類, 文書) ごとにまとめ、いちばん近い行を代表に出す。
人が見て問題ないと判断したものは build/src_add/check_ok.tsv (qa_id / 種類 / doc_id / 代表の行の一部 / 理由、タブ区切り。
行の一部を空にするとその文書の組を丸ごと) に書くと、「確認済み」に回って数えない。確認していないものが残れば終了コード 1。

使い方:
  python3 build/render_add.py && python3 bench/check_add.py [--topic 0.25] [--generic 8] [--generic-topic 0.5] [--unans 0.45] [--unans-num 0.25] [--quote 0.75] [--qtopic 0.3] [--low]
"""
import argparse
import json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
ADD = ROOT / "work" / "add"
VARIANTS = ("dirty", "clean", "alias", "ver", "table", "rename", "dup")
OK_FILE = ROOT / "build" / "src_add" / "check_ok.tsv"
OK_DIR = ROOT / "build" / "src_add" / "check_ok"  # 並列で書く組ごとのファイル (check_ok/<組>.tsv)
CONTENT = re.compile(r"[一-鿿々ァ-ヿA-Za-z0-9]")


def contains(text, key):
    """bench/alt_evidence.py の contains() と同じ (あちらは API の依存を読み込むので写した)"""
    pat = ("(?<![0-9])" if key[0].isdigit() else "") + re.escape(key) + ("(?![0-9])" if key[-1].isdigit() else "")
    return re.search(pat, text) is not None


def nfkc(s):
    return unicodedata.normalize("NFKC", s)


def grams(s):
    """漢字・カタカナ・英数字が 2 つ続く組 (ひらがなを含む組は話題の手がかりにならないので外す)"""
    s = nfkc(s)
    return {s[i:i + 2] for i in range(len(s) - 1) if CONTENT.match(s[i]) and CONTENT.match(s[i + 1])}


def split_doc(text):
    """先頭の --- の項目のうち配る文書に出るもの (title・header) と本文を行にする。"""
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    lines = [meta.get("title", ""), meta.get("header", "")] + text[m.end():].splitlines()
    return [nfkc(l) for l in lines]


def window(lines, i):
    """行の前後 1 行。表の行なら表の頭の行も足す。"""
    w = lines[max(0, i - 1):i + 2]
    if lines[i].startswith("|"):
        j = i
        while j > 0 and lines[j - 1].startswith("|"):
            j -= 1
        if j < i - 1:
            w = [lines[j]] + w
    return w


def load_added():
    docs = {}  # (variant, doc) -> lines
    for v in VARIANTS:
        d = ADD / v
        if not d.exists():
            sys.exit(f"{d} が無い。先に python3 build/render_add.py を実行する")
        for p in sorted(d.glob("D*.md")):
            docs[(v, p.stem)] = split_doc(p.read_text(encoding="utf-8"))
    return docs


def idf_table(docs):
    df, n = Counter(), 0
    for p in sorted((ROOT / "build" / "src").glob("D*.md")):
        for line in split_doc(p.read_text(encoding="utf-8")):
            df.update(grams(line))
            n += 1
    for (v, _), lines in docs.items():
        if v != "dirty":
            continue
        for line in lines:
            df.update(grams(line))
            n += 1
    return lambda g: math.log((n + 1) / (df[g] + 1)) + 0.5


def cover(target, w_grams, idf):
    if not target:
        return 0.0
    tot = sum(sorted(idf(g) for g in target))
    return sum(sorted(idf(g) for g in target & w_grams)) / tot


def load_ok():
    ok = []
    files = [OK_FILE] if OK_FILE.exists() else []
    files += sorted(OK_DIR.glob("*.tsv")) if OK_DIR.exists() else []
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            cols = line.split("\t")
            if len(cols) >= 5:
                ok.append(dict(qa=cols[0], kind=cols[1], doc=cols[2], snip=nfkc(cols[3]), why=cols[4]))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", type=float, default=0.25, help="KEY・STALE を出す話題の近さの下限")
    ap.add_argument("--unans", type=float, default=0.45, help="UNANS を出す話題の近さの下限 (数字を含まない行)")
    ap.add_argument("--unans-num", type=float, default=0.25, help="UNANS を出す話題の近さの下限 (数字を含む行)")
    ap.add_argument("--quote", type=float, default=0.75, help="QUOTE を出す根拠の文字列の重なりの下限")
    ap.add_argument("--qtopic", type=float, default=0.3, help="QUOTE で、あわせて求める質問の話題の近さの下限")
    ap.add_argument("--generic", type=int, default=8, help="既存の文書のうちこの本数以上に出るキーは、ありふれたキーとして扱う")
    ap.add_argument("--generic-topic", type=float, default=0.5, help="ありふれたキーの KEY・STALE を出す話題の近さの下限")
    ap.add_argument("--low", action="store_true", help="話題が遠いキーの一致も一覧にする")
    a = ap.parse_args()

    qas = [json.loads(l) for l in (ROOT / "qa" / "test.jsonl").open(encoding="utf-8")]
    docs = load_added()
    idf = idf_table(docs)
    ok = load_ok()
    s_texts = [nfkc(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "build" / "src").glob("D*.md"))]
    s_cache = {}

    def s_df(key):
        """既存の文書 (build/src) のうち、キーを含むものの本数"""
        if key not in s_cache:
            s_cache[key] = sum(1 for tx in s_texts if key in tx and contains(tx, key))
        return s_cache[key]

    hits = {}  # (qa, kind, doc, line) -> dict
    low = Counter()
    win_cache = {}

    def wgrams(key, lines, i):
        k = (key, i)
        if k not in win_cache:
            win_cache[k] = grams("\n".join(window(lines, i)))
        return win_cache[k]

    # 版をまたいで同じ行は 1 度だけ調べる。行 → その行が出る (版, 文書, 行番号) の一覧
    occ = defaultdict(list)
    for (v, doc), lines in docs.items():
        for i, line in enumerate(lines):
            if line.strip():
                occ[line].append((v, doc, i))
    ulines = list(occ)
    lgrams = {l: grams(l) for l in ulines}
    index = defaultdict(set)
    for l in ulines:
        for g in lgrams[l]:
            index[g].add(l)

    def add(q, kind, line, alt, score_fn, thr):
        """行が出る場所ごとに (前後の行を含めて) 近さを測り、下限以上なら記録する"""
        for v, doc, i in occ[line]:
            lines = docs[(v, doc)]
            s = score_fn(wgrams((v, doc), lines, i))
            if s < thr:
                if kind in ("KEY", "STALE"):
                    low[(q["qa_id"], kind, doc, alt)] += 1
                continue
            rec = hits.setdefault((q["qa_id"], kind, doc, line),
                                  dict(q=q, kind=kind, doc=doc, line=line, lines=lines, i=i, alt=alt, score=s, variants=[]))
            if v not in rec["variants"]:
                rec["variants"].append(v)

    for q in qas:
        qg = grams(q["question"])
        ans = q["answer"]
        keysets = [("KEY", alt) for alts in ans.get("keys", []) for alt in alts]
        keysets += [("STALE", alt) for alts in ans.get("stale", []) for alt in (alts if isinstance(alts, list) else [alts])]
        keysets = [(k, nfkc(alt)) for k, alt in keysets if len(nfkc(alt)) >= 2]
        quotes = [grams(e["quote"]) for e in q.get("evidence", []) if e.get("quote")]
        eg = set().union(*quotes) if quotes else set()
        # キーの一致: 行に含まれるか (まず速い in で絞る)。既存の文書の多くに出るキー (所属長・人事総務部など) は、
        # 話題がかなり近いときだけ出す
        for kind, alt in keysets:
            ag = grams(alt)
            thr = max(a.topic, a.generic_topic) if s_df(alt) >= a.generic else a.topic
            for line in ulines:
                if alt in line and contains(line, alt):
                    lc = 2 * cover(qg - ag, lgrams[line], idf)
                    add(q, kind, line, alt, lambda wg, lc=lc, ag=ag: min(cover(qg - ag, wg, idf), lc), thr)
        # 根拠の言い回し・答えがない質問の話題: 質問か根拠と 2 文字の組を共有する行だけ見る
        cand = set().union(*(index[g] for g in (qg | eg) if g in index)) if (qg | eg) else set()
        for line in sorted(cand):
            lg = lgrams[line]
            lq = cover(qg, lg, idf)
            for qq in quotes:
                c = cover(qq, lg, idf)
                if c >= a.quote:
                    # 定型の文 (施行日・所管の条) だけの一致を外すため、質問の話題も近い行に限る
                    add(q, "QUOTE", line, "", lambda wg, c=c: c if cover(qg, wg, idf) >= a.qtopic else 0, a.quote)
            if q["qtype"] == "unanswerable":
                le = cover(eg, lg, idf) if eg else 0
                # 質問にだけあって根拠 (近い話題の箇所) に無い語 = 文書に無いはずの答えの手がかり
                focus = qg - eg if eg else set()
                fhit = bool(focus & lg)

                def unans_score(wg, lq=lq, le=le):
                    s = min(cover(qg, wg, idf), 2 * lq)
                    if eg:
                        s = max(s, min(cover(eg, wg, idf), 2 * le) - 0.15)
                    return s
                add(q, "UNANS", line, "", lambda wg: unans_score(wg) if (unans_score(wg) >= a.unans or fhit) else 0, a.unans_num)
                if re.search(r"[0-9]", line):
                    # 答えは数・日付・期間のことが多い。数字を含む行は低い下限で、弱い候補 (UNANS?) として出す
                    add(q, "UNANS?", line, "", unans_score, a.unans_num)

    # (質問, 種類, 文書) ごとにまとめ、いちばん近い行を代表にする
    groups = {}
    for rec in hits.values():
        k = (rec["q"]["qa_id"], rec["kind"], rec["doc"])
        # 同点は行の文字列で決める (集合の順に左右されず、実行ごとに代表の行が変わらないように)
        if k not in groups or (round(rec["score"], 6), rec["line"]) > (round(groups[k]["score"], 6), groups[k]["line"]):
            n = groups[k]["n"] if k in groups else 0
            groups[k] = dict(rec, n=n)
        groups[k]["n"] += 1
    # 強い候補 (UNANS) と同じ組は、弱い候補 (UNANS?) から外す
    for (qa, kind, doc) in list(groups):
        if kind == "UNANS?" and (qa, "UNANS", doc) in groups:
            del groups[(qa, kind, doc)]
    pending, reviewed = [], []
    for rec in groups.values():
        m = next((o for o in ok if o["qa"] == rec["q"]["qa_id"] and o["kind"] == rec["kind"] and o["doc"] == rec["doc"]
                  and o["snip"] in rec["line"]), None)
        (reviewed if m else pending).append((rec, m))

    def show(rec):
        q = rec["q"]
        ans = q["answer"]
        print(f"[{rec['kind']}] {q['qa_id']} ({q['qtype']}, as_of {q['as_of']}) {q['question']}")
        if ans.get("keys"):
            print(f"    正解のキー: {' / '.join(a[0] for a in ans['keys'])}" +
                  (f"   古い値: {' / '.join((s[0] if isinstance(s, list) else s) for s in ans.get('stale', []))}" if ans.get("stale") else ""))
        print(f"    根拠: {', '.join(sorted({e['doc_id'] for e in q.get('evidence', [])})) or '(なし)'}")
        print(f"    {rec['doc']} [{','.join(rec['variants']) if len(rec['variants']) < 7 else '全部の版'}] 近さ {rec['score']:.2f}" +
              (f"  一致: 「{rec['alt']}」" if rec["alt"] else "") + (f"  (ほかに {rec['n'] - 1} 行)" if rec["n"] > 1 else ""))
        for j, l in enumerate(window(rec["lines"], rec["i"])):
            mark = "  >> " if l == rec["line"] else "     "
            text = l if len(l) <= 160 else l[:160] + "…"
            if rec["alt"] and l == rec["line"]:
                text = text.replace(rec["alt"], f"⟦{rec['alt']}⟧")
            print(f"  {mark}{text}")
        print()

    order = {"QUOTE": 0, "UNANS": 1, "KEY": 2, "STALE": 3, "UNANS?": 4}
    pending.sort(key=lambda x: (order[x[0]["kind"]] == 4, x[0]["q"]["qa_id"], order[x[0]["kind"]], x[0]["doc"]))
    full = [r for r, _ in pending if r["kind"] != "UNANS?"]
    weak = [r for r, _ in pending if r["kind"] == "UNANS?"]
    print(f"== 確かめる ({len(full)} 件、質問・種類・文書ごと) ==\n")
    for rec in full:
        show(rec)
    if weak:
        print(f"== 弱い候補 UNANS? ({len(weak)} 件): 答えがない質問と話題がやや近く、数字を含む行。答えを与えていないかだけ見る ==")
        for rec in weak:
            line = rec["line"] if len(rec["line"]) <= 90 else rec["line"][:90] + "…"
            print(f"  {rec['q']['qa_id']} {rec['doc']} {rec['score']:.2f} 「{rec['q']['question'][:40]}」 >> {line}")
        print()
    if reviewed:
        print(f"== 確認済み ({len(reviewed)} 件、build/src_add/check_ok.tsv) ==")
        for rec, m in sorted(reviewed, key=lambda x: (x[0]["q"]["qa_id"], x[0]["doc"])):
            print(f"  {rec['q']['qa_id']} {rec['kind']:5} {rec['doc']}: {m['why']}")
        print()
    print(f"話題が遠いキーの一致 (出していない): {len(low)} 組")
    if a.low:
        for (qa, kind, doc, alt), n in sorted(low.items()):
            print(f"  {qa} {kind} {doc} 「{alt}」 {n} 行")
    kinds = Counter(r["kind"] for r, _ in pending)
    print("集計 (確かめる): " + (", ".join(f"{k} {kinds[k]}" for k in order if kinds[k]) or "なし"))
    sys.exit(1 if pending else 0)


if __name__ == "__main__":
    main()
