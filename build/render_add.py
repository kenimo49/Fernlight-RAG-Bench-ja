"""規模の段 (issue #3) で足す文書 build/src_add/Dxxx.md を、7 つの版に書き分ける。

足す文書は 1 本の原稿に、版で変わる汚れだけを印で書く (書き方は design/scale-plan.md §4)。

    {{ALIAS:X12401|精算くん|経費精算システム（通称：精算くん）}}
       ^種類 ^台帳の行 ^汚れあり版の文 ^汚れなし版の文

- dirty (汚れあり) は全部の印の左、clean (汚れなし) は全部の印の右を使う
- alias / ver / table / rename / dup は clean と同じで、その種類の印だけ左を使う
- 種類は ALIAS VER TABLE RENAME DUP OVR。分けられない重なりは ALIAS+DUP のように + でつなぐ (どちらの版でも左)
- OVR は dirty だけ左 (1種類ずつの版を作らないので、既存の build/src_* と同じ扱い)
- 印の中の文に | { } を書くときは \\| \\{ \\} 。印は入れ子にしてよい。左右どちらかを空にしてよい
- NEAR EFF REF EXC DEF NOTE RENUM は印にしない (全部の版にふつうの文として残す)

出力: work/add/<版>/Dxxx.md (work/ は git に入れない)。印の書き損じ・台帳との食い違いがあれば止まる。

使い方: python3 build/render_add.py [Dxxx ...]
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "build" / "src_add"
OUT = ROOT / "work" / "add"
LEDGER = ROOT / "design" / "ledger-parts"
VARIANTS = ("dirty", "clean", "alias", "ver", "table", "rename", "dup")
KINDS = {"ALIAS", "VER", "TABLE", "RENAME", "DUP", "OVR"}
PLAIN_KINDS = {"NEAR", "EFF", "REF", "EXC", "DEF", "NOTE", "RENUM"}
META_KEYS = ("doc_id", "title", "kind", "owner", "format", "version", "tier")
M_RANGE = range(101, 161)  # D101-D160 は M (と L)、D161-D250 は L だけ


class MarkupError(Exception):
    pass


class Mark:
    def __init__(self, kinds, xid, left, right, line):
        self.kinds, self.xid, self.left, self.right, self.line = kinds, xid, left, right, line


def line_of(s, pos):
    return s.count("\n", 0, pos) + 1


def parse(s, pos=0, inside=False):
    """s[pos:] を読み、(部品の列, 止まった位置) を返す。inside のときは | か }} で止まる。"""
    nodes, buf = [], []
    while pos < len(s):
        c = s[pos]
        if inside and c == "\\" and pos + 1 < len(s) and s[pos + 1] in "|{}\\":
            buf.append(s[pos + 1])
            pos += 2
            continue
        if s.startswith("{{", pos):
            if buf:
                nodes.append("".join(buf))
                buf = []
            mark, pos = parse_mark(s, pos)
            nodes.append(mark)
            continue
        if s.startswith("}}", pos):
            if inside:
                break
            raise MarkupError(f"{line_of(s, pos)}行目: 対になる {{{{ の無い }}}}")
        if inside and c == "|":
            break
        buf.append(c)
        pos += 1
    if buf:
        nodes.append("".join(buf))
    return nodes, pos


def parse_mark(s, pos):
    start = pos
    m = re.compile(r"\{\{([A-Z+]+):(X\d{5})\|").match(s, pos)
    if not m:
        head = s[pos:pos + 30].split("\n")[0]
        raise MarkupError(f"{line_of(s, pos)}行目: 印の頭が読めない (書き方は {{{{種類:X12345|左|右}}}}): {head}")
    kinds = m.group(1).split("+")
    bad = [k for k in kinds if k not in KINDS]
    if bad:
        hint = " (NEAR などは印にせず、ふつうの文で書く)" if set(bad) & PLAIN_KINDS else ""
        raise MarkupError(f"{line_of(s, pos)}行目: 知らない種類 {'+'.join(bad)}{hint}")
    pos = m.end()
    sides = []
    while True:
        nodes, pos = parse(s, pos, inside=True)
        sides.append(nodes)
        if pos >= len(s):
            raise MarkupError(f"{line_of(s, start)}行目: 閉じていない印 ({m.group(2)})")
        if s.startswith("}}", pos):
            pos += 2
            break
        pos += 1  # |
    if len(sides) != 2:
        raise MarkupError(f"{line_of(s, start)}行目: {m.group(2)} の左右が {len(sides)} つある (2 つにする。文の中の | は \\| と書く)")
    return Mark(kinds, m.group(2), sides[0], sides[1], line_of(s, start)), pos


def render(nodes, variant):
    out = []
    for n in nodes:
        if isinstance(n, str):
            out.append(n)
            continue
        left = variant == "dirty" or (variant.upper() in n.kinds and "OVR" not in n.kinds)
        out.append(render(n.left if left else n.right, variant))
    return "".join(out)


def walk(nodes):
    for n in nodes:
        if isinstance(n, Mark):
            yield n
            yield from walk(n.left)
            yield from walk(n.right)


def read_ledger(doc_id):
    """design/ledger-parts/Dxxx.md の行 {ID: {種類}}"""
    path = LEDGER / f"{doc_id}.md"
    rows = {}
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*(X\d+)\s*\|\s*([^|]+?)\s*\|", line)
        if m:
            rows[m.group(1)] = set(re.split(r"[\s+・/,]+", m.group(2))) - {""}
    return rows


def check_meta(path, text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise MarkupError("先頭の --- の項目が無い")
    meta = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        meta[k.strip()] = v.strip()
    missing = [k for k in META_KEYS if not meta.get(k)]
    if missing:
        raise MarkupError(f"先頭の項目が足りない: {', '.join(missing)}")
    if not re.fullmatch(r"D\d{3}", path.stem) or meta["doc_id"] != path.stem:
        raise MarkupError(f"doc_id ({meta['doc_id']}) とファイル名 ({path.stem}) が合わない")
    tier = "M" if int(path.stem[1:]) in M_RANGE else "L"
    if meta["tier"] != tier:
        raise MarkupError(f"tier が {meta['tier']} だが、番号からは {tier}")
    if meta["format"].split()[0] not in ("docx", "html", "pdf", "xlsx"):
        raise MarkupError(f"format が読めない: {meta['format']}")
    return meta


def body_len(text):
    m = re.match(r"---\n.*?\n---\n", text, re.S)
    return len(text[m.end():])


def process(path):
    text = path.read_text(encoding="utf-8")
    nodes, _ = parse(text)
    marks = list(walk(nodes))
    errors, warns = [], []
    doc = path.stem
    for mk in marks:
        if mk.xid[1:4] != doc[1:]:
            errors.append(f"{mk.line}行目: {mk.xid} は {doc} の台帳の番号ではない (X{doc[1:]}NN)")
    ledger = read_ledger(doc)
    if ledger is None:
        if marks:
            errors.append(f"台帳 design/ledger-parts/{doc}.md が無い")
    else:
        for mk in marks:
            if mk.xid not in ledger:
                errors.append(f"{mk.line}行目: {mk.xid} が台帳に無い")
            elif not set(mk.kinds) <= ledger[mk.xid]:
                errors.append(f"{mk.line}行目: {mk.xid} の種類 {'+'.join(mk.kinds)} が台帳 ({' '.join(sorted(ledger[mk.xid]))}) に無い")
        used = {mk.xid for mk in marks}
        for xid, kinds in ledger.items():
            if kinds & KINDS and xid not in used:
                warns.append(f"{xid} ({' '.join(sorted(kinds))}) は版で変わる種類なのに、原稿に印が無い")
    outs = {}
    if not errors:
        for v in VARIANTS:
            t = render(nodes, v)
            if "{{" in t or "}}" in t:
                errors.append(f"{v} 版に {{{{ か }}}} が残った")
            outs[v] = t
        try:
            meta = check_meta(path, outs["dirty"])
            check_meta(path, outs["clean"])
        except MarkupError as e:
            errors.append(str(e))
    return outs, errors, warns, (meta if not errors else None), len(marks)


def main():
    names = sys.argv[1:]
    paths = [SRC / f"{n}.md" for n in names] if names else sorted(SRC.glob("D*.md"))
    failed = False
    totals = {}
    print(f"{'doc':5} {'tier':4} {'形式':5} {'印':>3} {'dirty':>6} {'clean':>6}  title")
    for path in paths:
        try:
            outs, errors, warns, meta, n = process(path)
        except MarkupError as e:
            outs, errors, warns, meta, n = {}, [str(e)], [], None, 0
        for w in warns:
            print(f"  注意 {path.stem}: {w}")
        if errors:
            failed = True
            for e in errors:
                print(f"  誤り {path.stem}: {e}")
            continue
        for v, t in outs.items():
            d = OUT / v
            d.mkdir(parents=True, exist_ok=True)
            (d / path.name).write_text(t, encoding="utf-8")
        dl, cl = body_len(outs["dirty"]), body_len(outs["clean"])
        totals.setdefault(meta["tier"], [0, 0, 0])
        totals[meta["tier"]][0] += 1
        totals[meta["tier"]][1] += dl
        totals[meta["tier"]][2] += cl
        print(f"{path.stem:5} {meta['tier']:4} {meta['format'].split()[0]:5} {n:>3} {dl:>6} {cl:>6}  {meta['title']}")
    for tier, (n, dl, cl) in sorted(totals.items()):
        print(f"計 {tier}: {n} 本、dirty {dl:,} 字、clean {cl:,} 字")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
