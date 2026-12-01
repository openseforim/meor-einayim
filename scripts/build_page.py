"""Build the side-by-side page for one chapter of Imrei Binah.

Usage: py -3.13 scripts/build_page.py 16
The title, subtitle, Hebrew title, printed pages and status come from data/chapters.json.
The script also rewrites the chapter table of docs/index.html from data/chapters.json.

Inputs (in data/):
  imrei-binah-NN.he.txt      one Hebrew segment on each line; a blank line between paragraphs
  imrei-binah-NN.en.txt      one English segment for each Hebrew segment, same blank lines
  imrei-binah-NN.notes.json  notes for the marks "⚠n"
Output: docs/imrei-binah-NN.html
The script stops if the Hebrew and English paragraph or segment counts do not agree.
"""
import html
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
SCAN = "https://archive.org/details/sefermeorenayim00ross"
REPO = "https://github.com/openseforim/meor-einayim"
# set the saved theme before the first paint (no flash)
FONTS = '<link rel="preconnect" href="https://fonts.googleapis.com">\n<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Serif:ital,wght@0,400;0,600;1,400&family=Noto+Serif+Hebrew:wght@400;600&display=swap">\n'
THEME_JS = "<script>try{var t=localStorage.getItem('os-theme');if(t)document.documentElement.setAttribute('data-theme',t)}catch(e){}</script>"


def site_header(active: str = "") -> str:
    links = [("index.html", "Chapters"), ("introduction.html", "Introduction"), (REPO, "Code and data")]
    nav = " ".join(f'<a href="{h}"{' aria-current="page"' if h == active else ''}>{t}</a>' for h, t in links)
    nav += ('<label class="theme">Theme <select id="theme" aria-label="Colour theme">'
            '<option value="">Auto</option><option value="light">Light</option><option value="paper">Paper</option>'
            '<option value="dark">Dark</option></select></label>')
    return (f'<header class="site"><div class="bar"><a class="brand" href="index.html">Azariah de\' Rossi, <i>Me\'or Einayim</i> '
            f'<span>· reading edition</span></a><nav>{nav}</nav></div></header>')


def read_blocks(path: Path):
    blocks, cur = [], []
    for raw in path.read_text(encoding="utf-8").split("\n"):
        line = raw.strip()
        if line:
            cur.append(line)
        elif cur:
            blocks.append(cur)
            cur = []
    if cur:
        blocks.append(cur)
    return blocks


def fmt_en(text: str) -> str:
    text = html.escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]", r'<span class="ref">[\1]</span>', text)
    text = re.sub(r"\s*⚠(\d+)", r'<a class="warn" href="#n\1" id="r\1" title="uncertain rendering">⚠\1</a>', text)
    return text


def heb_num(n: int) -> str:
    """1 -> א, 15 -> טו, 16 -> טז, 60 -> ס (chapter numbers as printed)."""
    if n in (15, 16):
        return {15: "טו", 16: "טז"}[n]
    tens = ["", "י", "כ", "ל", "מ", "נ", "ס", "ע", "פ", "צ"][n // 10]
    ones = ["", "א", "ב", "ג", "ד", "ה", "ו", "ז", "ח", "ט"][n % 10]
    return tens + ones


def main() -> None:
    num = int(sys.argv[1])
    meta = json.loads((ROOT / "data" / "chapters.json").read_text(encoding="utf-8"))[str(num)]
    title, subtitle = f"Imrei Binah, chapter {num}", meta["title_en"]
    stem = f"imrei-binah-{num:02d}"
    he = read_blocks(ROOT / "data" / f"{stem}.he.txt")
    en = read_blocks(ROOT / "data" / f"{stem}.en.txt")
    notes = json.loads((ROOT / "data" / f"{stem}.notes.json").read_text(encoding="utf-8"))

    bad = 0
    if len(he) != len(en):
        bad += 1
        print(f"paragraph count: Hebrew {len(he)}, English {len(en)}")
    for i, (h, e) in enumerate(zip(he, en)):
        if len(h) != len(e):
            bad += 1
            print(f"paragraph {i + 1}: Hebrew {len(h)} segments, English {len(e)}: {e[0][:50]}")
    marks = set(re.findall(r"⚠(\d+)", "\n".join(l for b in en for l in b)))
    if marks != set(notes):
        bad += 1
        print(f"note marks {sorted(marks, key=int)} do not agree with notes {sorted(notes, key=int)}")
    if bad:
        sys.exit("alignment errors; no page written")

    breaks = page_breaks([l for b in he for l in b], meta["leaves"])
    rows, seg = [], 0
    for pnum, (h, e) in enumerate(zip(he, en), 1):
        rows.append(f'<section class="blk prose" id="p{pnum}">')
        for j, (hl, el) in enumerate(zip(h, e)):
            seg += 1
            # a fixed link to the paragraph, as the Bochart reader: the ¶ at its end (chapter.html#p3)
            anchor = (f' <a class="anchor" href="#p{pnum}" title="Link to paragraph {pnum}" '
                      f'aria-label="Link to paragraph {pnum}">¶</a>') if j == len(h) - 1 else ""
            rows.append(
                f'<div class="row" id="s{seg}"><a class="ln" href="#s{seg}" title="Link to segment {seg}">{seg}</a>'
                f'<p class="he" lang="he" dir="rtl">{he_with_breaks(hl, breaks.get(seg - 1, []))}</p>'
                f'<p class="en">{"".join(pb_mark(lf) + " " for _, lf in breaks.get(seg - 1, []))}{fmt_en(el)}{anchor}</p></div>'
            )
        rows.append("</section>")

    note_rows = "\n".join(
        f'<li id="n{k}"><a href="#r{k}">⚠{k}</a> <span lang="he" dir="rtl" class="he-inline">{html.escape(v["he"], quote=False)}</span>'
        f' — {html.escape(v["note"], quote=False)}</li>'
        for k, v in notes.items()
    )

    done = sorted(int(k) for k in json.loads((ROOT / "data" / "chapters.json").read_text(encoding="utf-8"))
                  if (ROOT / "data" / f"imrei-binah-{int(k):02d}.en.txt").exists())
    i = done.index(num)
    prevnext = " · ".join(x for x in [
        f'<a href="imrei-binah-{done[i - 1]:02d}.html" rel="prev">← Chapter {done[i - 1]}</a>' if i > 0 else "",
        f'<a href="imrei-binah-{done[i + 1]:02d}.html" rel="next">Chapter {done[i + 1]} →</a>' if i + 1 < len(done) else ""] if x)
    thumbs = scan_thumbs(meta["leaves"])
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} — Azariah de' Rossi, Me'or Einayim</title>
{FONTS}<link rel="stylesheet" href="style.css?v={stamp('style.css')}">
{THEME_JS}
<link rel="stylesheet" href="/assets/os.css">
<script src="/assets/os.js" defer></script>
</head>
<body>
{site_header()}
<header class="chapter">
<nav class="crumb" aria-label="Chapters"><span><a href="index.html">All chapters</a> · <i>Imrei Binah</i> {num}</span><span class="pn">{prevnext.replace(" · ", " ")}</span></nav>
<p class="title-he" lang="he" dir="rtl">אמרי בינה, פרק {heb_num(num)}</p>
<p class="sub-he" lang="he" dir="rtl">{html.escape(meta["title_he"])}</p>
<h1>{html.escape(title).replace('Imrei Binah', '<i>Imrei Binah</i>', 1)}</h1>
<p class="sub">{html.escape(subtitle)}</p>
<details class="about"><summary>About this text</summary>
<p class="meta">{html.escape(meta["status"])}</p>
<p class="meta">{seg} segments in {len(he)} paragraphs. The division into segments and paragraphs is the translator's.
Text in <span class="ref">[gray brackets]</span> is added by the translator: references and supplied words.
<a class="warn" href="#notes">⚠</a> marks an uncertain rendering.
Fixed links: <code>#p3</code> is a paragraph (the ¶ at its end), <code>#s12</code> a segment (its number).
<a class="pb" href="#">[p. 210]</a> marks where a printed page starts and links to its scan: at the exact place in the Hebrew, at the start of the segment in the English.
Hebrew text: the <a href="{SCAN}">Vilna 1863–66 printing</a> (series Kiryat Sefer), {meta["pages"]}, {meta["source_note"]} The notes in Rashi type (additions by the author and by later scholars) are not included.</p>
</details>
<div class="scans" aria-label="Scans of the printed pages">{thumbs}</div>
</header>
<main>
{chr(10).join(rows)}
</main>
<footer id="notes">
<h2>Uncertain renderings</h2>
<ul class="notes">
{note_rows}
</ul>
<p>{prevnext} · <a href="index.html">All chapters</a> · <a href="{REPO}">Code and data</a></p>
</footer>
<script src="app.js?v={stamp('app.js')}"></script>
</body>
</html>
"""
    out = ROOT / "docs" / f"{stem}.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out}: {len(he)} paragraphs, {seg} segments, {len(notes)} notes")
    write_index()


PART2 = 289  # scan leaf of page 1 of the edition's second part (Yemei Olam, Imrei Binah ch. 29)


def printed(leaf: int) -> str:
    """The printed page of a scan leaf: part 1 is leaf - 24 (leaf 288 = p. 264); part 2 starts its
    own page count at leaf 289."""
    return f"II p. {leaf - PART2 + 1}" if leaf >= PART2 else f"p. {leaf - 24}"


def scan_url(leaf: int) -> str:
    return f"https://archive.org/details/sefermeorenayim00ross/page/n{leaf - 1}/mode/1up"


def pb_mark(leaf: int) -> str:
    """The mark where a printed page starts, linking to its scan (as the Bochart reader)."""
    return (f'<a class="pb" href="{scan_url(leaf)}" target="_blank" rel="noopener" '
            f'title="Start of {printed(leaf)} (scan)">[{printed(leaf)}]</a>')


def page_breaks(segs: list[str], leaves) -> dict:
    """Where each printed page starts in the chapter's Hebrew: {segment index: [(char offset, leaf)]}.
    The OCR is kept page by page (data/ocr/<Opus>/<leaf>.json); the first words of each page are found
    in the corrected text, in order. The first page of the chapter starts at segment 1. A page whose
    first words are not found (changed by the vote, or a page that belongs to the next chapter) is
    left out."""
    import model_eval as ME
    ocr = ROOT / "data" / "ocr" / "anthropic_claude-opus-5.5@low"
    toks = []  # (segment, char offset, normalized word)
    for si, s in enumerate(segs):
        for m in re.finditer(r"\S+", s):
            for w in ME.norm(m.group(0)).split():
                toks.append((si, m.start(), w))
    words = [t[2] for t in toks]
    out = {0: [(0, leaves[0])]}
    pos = 0
    for leaf in range(leaves[0] + 1, leaves[1] + 1):
        f = ocr / f"{leaf}.json"
        if not f.exists():
            continue
        pw = ME.norm(json.loads(f.read_text(encoding="utf-8"))["text"]).split()
        hit = None
        for skip in range(0, 8):  # the first words may differ after the vote: try from the 2nd, 3rd ...
            for k in (5, 4, 3):
                key = pw[skip:skip + k]
                if len(key) < k:
                    continue
                for i in range(pos, len(words) - k + 1):
                    if words[i:i + k] == key:
                        hit = i - skip if i - skip >= pos else i
                        break
                if hit is not None:
                    break
            if hit is not None:
                break
        if hit is None:
            continue
        si, off, _ = toks[hit]
        out.setdefault(si, []).append((off, leaf))
        pos = hit + 1
    return out


def he_with_breaks(s: str, marks: list) -> str:
    """The Hebrew segment, escaped, with the page marks at their places."""
    parts, last = [], 0
    for off, leaf in sorted(marks):
        parts.append(html.escape(s[last:off], quote=False))
        parts.append(pb_mark(leaf) + " ")
        last = off
    parts.append(html.escape(s[last:], quote=False))
    return "".join(parts)


def scan_thumbs(leaves) -> str:
    """Thumbnails of the chapter's scan pages, each linking to the page in the archive.org viewer.
    Made from the page images in source/pages/ and kept in docs/scans/ (archive.org's IIIF server
    is too slow on some pages to serve them live). Printed pages: printed()."""
    from PIL import Image
    out = []
    for leaf in range(leaves[0], leaves[1] + 1):
        t = ROOT / "docs" / "scans" / f"{leaf}.jpg"
        if not t.exists():
            src = ROOT / "source" / "pages" / f"{leaf}.jpg"
            if not src.exists():
                continue
            t.parent.mkdir(exist_ok=True)
            im = Image.open(src).convert("RGB")
            im.thumbnail((160, 400))
            im.save(t, quality=70, optimize=True)
        out.append(f'<a href="https://archive.org/details/sefermeorenayim00ross/page/n{leaf - 1}/mode/1up" target="_blank" '
                   f'rel="noopener" title="Scan of {printed(leaf)} (archive.org)"><img loading="lazy" src="scans/{leaf}.jpg" '
                   f'alt="Scan of {printed(leaf)}" width="80"><span>{printed(leaf)}</span></a>')
    return "".join(out)


def stamp(name: str) -> str:
    """Short hash of a docs/ file, so a browser never pairs a new page with an old cached file."""
    import hashlib
    return hashlib.sha1((ROOT / "docs" / name).read_bytes()).hexdigest()[:8]


SECTIONS = [(1, 13, "Section 1 · chapters 1–13"), (14, 28, "Section 2 · chapters 14–28"),
            (29, 44, "Section 3, Yemei Olam · chapters 29–44"), (45, 60, "Section 4 · chapters 45–60")]


def write_index() -> None:
    """docs/index.html: the head kept from the file (postbuild owns it), the body built here: title, link to the
    introduction, the contents in the shared layout (openseforim-site/tools/toc.py), and the edition notes folded."""
    sys.path.insert(0, str(ROOT.parent / "openseforim-site" / "tools"))
    import toc
    chapters = json.loads((ROOT / "data" / "chapters.json").read_text(encoding="utf-8"))
    sections = []
    for lo, hi, label in SECTIONS:
        items = []
        for n in range(lo, hi + 1):
            if str(n) not in chapters or not (ROOT / "docs" / f"imrei-binah-{n:02d}.html").exists():
                continue
            title = re.sub(r"^(The (first|second|third|fourth) section|Yemei Olam, the third section): ", "",
                           chapters[str(n)]["title_en"])
            items.append({"href": f"imrei-binah-{n:02d}.html", "n": n, "title": html.escape(title[0].upper() + title[1:])})
        if items:
            sections.append({"label": label, "items": items})
    contents = toc.render([{"title": None, "sections": sections}])
    edition = (ROOT / "data" / "index_edition.html").read_text(encoding="utf-8")
    idx = ROOT / "docs" / "index.html"
    head = idx.read_text(encoding="utf-8").split("<body>", 1)[0]
    head = re.sub(r'<link rel="stylesheet" href="style\.css[^"]*">\n(<script>try.*?</script>\n)?',
                  lambda m: f'<link rel="stylesheet" href="style.css?v={stamp("style.css")}">\n{THEME_JS}\n', head, count=1)
    if "fonts.googleapis.com" not in head:
        head = head.replace('<link rel="stylesheet" href="style.css', FONTS + '<link rel="stylesheet" href="style.css', 1)
    body = f"""<body>
{site_header("index.html")}
<header class="intro">
<h1>Azariah de' Rossi, <i>Me'or Einayim</i></h1>
<p class="sub"><i>Imrei Binah</i>, in Hebrew with an English translation · <span lang="he" dir="rtl">מאור עינים</span></p>
</header>
<article>
<p class="about-link"><a href="introduction.html">About the book →</a></p>
{contents}

<details class="os-edition"><summary>About this edition: the sources, the method, other translations</summary>
{edition}</details>
</article>
<script src="app.js?v={stamp('app.js')}"></script>
</body>
</html>
"""
    idx.write_text(head + body, encoding="utf-8")
    introduction_page()


def introduction_page() -> None:
    """docs/introduction.html from INTRODUCTION.md (an introduction to the book for readers)."""
    import markdown
    md = (ROOT / "INTRODUCTION.md").read_text(encoding="utf-8")
    title = re.match(r"# (.*)\n", md).group(1)
    md = re.sub(r"^# .*\n", "", md, count=1)
    body = markdown.markdown(md, extensions=["extra"])
    title_html = re.sub(r"\*(.+?)\*", r"<i>\1</i>", html.escape(title, quote=False))
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Introduction — Azariah de' Rossi, Me'or Einayim</title>
<meta name="description" content="Azariah de' Rossi and his Me'or Einayim (Mantua, 1573–75): the author, the Ferrara earthquake, the parts of the book, his method, the ban and the later reception.">
{FONTS}<link rel="stylesheet" href="style.css?v={stamp('style.css')}">
{THEME_JS}
<link rel="stylesheet" href="/assets/os.css">
<script src="/assets/os.js" defer></script>
</head>
<body>
{site_header("introduction.html")}
<header class="chapter">
<nav class="crumb" aria-label="Chapters"><span><a href="index.html">All chapters</a> · Introduction</span></nav>
<p class="title-he" lang="he" dir="rtl">מאור עינים לר' עזריה מן האדומים</p>
<h1>{title_html}</h1>
</header>
<article class="intro-text">
{body}
</article>
<footer><p><a href="index.html">All chapters</a> · <a href="imrei-binah-01.html">Begin with chapter 1 →</a></p></footer>
<script src="app.js?v={stamp('app.js')}"></script>
</body>
</html>
"""
    (ROOT / "docs" / "introduction.html").write_text(page, encoding="utf-8")
    print("wrote docs/introduction.html")


if __name__ == "__main__":
    main()


# --- Open Seforim post-build: canonical and social tags, descriptions, lang, CSS/JS version stamps.
# The tool lives in the org site clone (openseforim-site/tools/postbuild.py); the build stops if it is missing or fails.
def _os_postbuild():
    import subprocess
    from pathlib import Path as _P
    claude = _P(__file__).resolve().parents[2]
    tool = claude / "openseforim-site" / "tools" / "postbuild.py"
    if not tool.exists():
        sys.exit(f"Open Seforim postbuild not found: {tool} (clone openseforim-site beside this repo)")
    subprocess.run([sys.executable, str(tool), "meor-einayim", str(claude / "meor-einayim/docs")], check=True)


if __name__ == "__main__":
    import sys
    _os_postbuild()
