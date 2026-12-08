"""
Build the web version of the full white paper.

Converts the newest ai_avatar_democracy_vX.Y.md into white_paper_full.html and
dresses it in the short v1.0 page's visual language, so the two read as one
site. Re-run whenever the Markdown paper changes:

    pip install markdown beautifulsoup4
    py -3 docs/build_white_paper.py

The Markdown stays the single source of truth; this script only presents it.
Recognised patterns (see the restyle_* functions) become the short page's
components: hero header, "Part 03" eyebrows, hypothesis / limitation / problem
cards, "is / isn't" boxes, numbered design-decision rows, problem tiers,
a timeline, call-outs, and the short page's three diagrams. Anything not
recognised falls back to plain, well-styled prose, so new content never breaks
the build — it just looks plainer until a pattern is added.

Also: citations such as [R12] (and bare ids in table cells) link to Appendix A,
bare URLs become links, wide tables and diagrams swipe sideways on phones.
"""

from __future__ import annotations

import copy
import html
import re
from pathlib import Path

import markdown
from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = Path(__file__).resolve().parent.parent
SHORT_PAGE = ROOT / "ai_avatar_democracy_v1.0.html"
FULL_PAGE = ROOT / "white_paper_full.html"  # stable name: the short page's button links here


def latest_paper() -> tuple[Path, str]:
    """The newest ai_avatar_democracy_vX.Y.md (the full paper) and its version."""
    papers = []
    for p in ROOT.glob("ai_avatar_democracy_v*.md"):
        m = re.fullmatch(r"ai_avatar_democracy_v(\d+)\.(\d+)\.md", p.name)
        if m:
            papers.append(((int(m.group(1)), int(m.group(2))), p))
    if not papers:
        raise SystemExit("No ai_avatar_democracy_vX.Y.md found")
    (major, minor), path = max(papers)
    return path, f"{major}.{minor}"


SOURCE, VERSION = latest_paper()
OUTPUT = FULL_PAGE

# Citation ids used by Appendix A: S1..S8 (supporting sources), R1..R24 (related work).
CITE_ID = r"[SR]\d{1,2}"

EXTRA_CSS = """
  /* ── Full-paper additions (generated page) ── */
  .topbar {
    display: flex; justify-content: space-between; align-items: center; gap: 12px;
    font-size: 14px; margin-bottom: 8px;
  }
  .topbar a { color: var(--accent-purple); text-decoration: none; font-weight: 500; }
  .topbar a:hover { text-decoration: underline; }
  .topbar .version { color: var(--text-tertiary); font-family: ui-monospace, monospace; font-size: 12px; }

  .hero-note { font-size: 14px; color: var(--text-tertiary); font-style: italic;
               max-width: 560px; margin: 24px auto 0; line-height: 1.6; }

  .paper h2, .paper h3, .paper [id] { scroll-margin-top: 16px; }
  .paper hr { display: none; }
  .paper ul, .paper ol { padding-left: 24px; margin: 0 0 18px; }
  .paper li { margin-bottom: 6px; }
  .paper li > ul, .paper li > ol { margin: 6px 0 0; }
  .paper a { color: var(--accent-blue); overflow-wrap: anywhere; }
  .paper a.cite { text-decoration: none; font-size: 0.85em; white-space: nowrap; }
  .paper a.cite:hover { text-decoration: underline; }

  /* contents box: numbered, linked */
  .toc-list a { color: var(--text-secondary); text-decoration: none; }
  .toc-list a:hover { color: var(--accent-purple); }

  /* cards */
  .card-stack { display: grid; gap: 14px; margin: 24px 0 32px; }
  .stat-card-desc { font-size: 15px; line-height: 1.6; color: var(--text-secondary); }
  .stat-card-desc p { margin: 0 0 10px; font-size: inherit; color: inherit; }
  .stat-card ul { padding-left: 20px; margin: 6px 0 0; font-size: 15px; line-height: 1.55; color: var(--text-secondary); }
  .stat-card li { margin-bottom: 6px; }
  .stat-card.hypothesis { border-left: 3px solid var(--accent-teal); }
  .stat-card.limitation-full { border-left: 3px solid var(--accent-coral); }
  .stat-card.framing { margin: 20px 0; }
  .stat-card.framing + .stat-card.framing { border-left-color: var(--accent-amber); }
  .stat-card.framing + .stat-card.framing .stat-card-num,
  .stat-card.framing + .stat-card.framing .kv { color: var(--accent-amber); }
  .callout.warn > strong:first-child { display: block; margin-bottom: 8px; }
  .stat-card.limitation-full .stat-card-num { color: var(--accent-coral); }
  .kv { display: block; margin: 12px 0 2px; font-size: 12px; font-weight: 600;
        letter-spacing: 0.6px; text-transform: uppercase; color: var(--accent-teal); }
  .limitation .kv, .limitation-full .kv { color: var(--accent-coral); }

  /* version badges */
  .v11 { display: inline-block; font-size: 11px; font-weight: 600; letter-spacing: 0.3px;
         padding: 1px 8px; border-radius: 100px; vertical-align: 1px; white-space: nowrap;
         background: var(--accent-purple-bg); color: var(--accent-purple); }
  .v11.new { background: var(--accent-green-bg); color: var(--accent-green); }
  .v11-note { color: var(--text-tertiary); }

  /* call-outs */
  .callout p { margin: 0; color: inherit; font-size: inherit; }
  .callout p + p { margin-top: 10px; }
  .callout.warn { background: var(--accent-amber-bg); color: var(--accent-amber); border-left-color: var(--accent-amber); }

  /* design decisions */
  .design-category > p { font-size: 15px; color: var(--text-secondary); margin: 4px 0 8px; }
  .design-item-text { color: var(--text-primary); }
  .design-item-num { font-variant-numeric: tabular-nums; }

  /* problem tiers */
  .problem-tier.open { background: var(--accent-blue-bg); border-left: 3px solid var(--accent-blue); }
  .problem-tier.open .problem-tier-title { color: var(--accent-blue); }
  .problem-tier > p { font-size: 15px; margin: 8px 0; color: var(--text-secondary); }
  .problem-list li strong:first-child { display: block; margin-bottom: 2px; color: var(--text-primary); }
  .problem-list li:last-child { border-bottom: none; }

  /* timeline */
  .timeline-desc { font-size: 15px; line-height: 1.6; color: var(--text-secondary); }

  /* invitation (left-aligned: it holds lists) */
  .paper .invitation { text-align: left; }
  .paper .invitation h2 { text-align: center; }
  .paper .invitation .section-eyebrow { margin-top: 0; text-align: center; }
  .paper .invitation ul { color: var(--text-secondary); }
  .paper .invitation .version-badge, .paper .invitation .back-short { display: block; width: max-content; margin-left: auto; margin-right: auto; }
  .back-short { margin-top: 20px; font-weight: 500; }
  .back-short a { color: var(--accent-purple); text-decoration: none; }

  /* tables */
  .table-wrap {
    overflow-x: auto; -webkit-overflow-scrolling: touch;
    margin: 24px 0; border: 0.5px solid var(--border); border-radius: 12px;
    background: var(--bg-card);
    /* break out of the 760px reading column so the 6-column table can breathe */
    width: min(1080px, calc(100vw - 48px)); position: relative; left: 50%; transform: translateX(-50%);
  }
  .table-wrap table { border-collapse: collapse; width: 100%; min-width: 640px; font-size: 14px; line-height: 1.5; }
  .table-wrap th {
    text-align: left; padding: 10px 14px; font-size: 12px; font-weight: 500;
    color: var(--text-secondary); background: var(--bg-secondary);
    text-transform: uppercase; letter-spacing: 0.4px; border-bottom: 0.5px solid var(--border);
  }
  .table-wrap td { padding: 10px 14px; border-bottom: 0.5px solid var(--border); vertical-align: top; }
  .table-wrap tr:last-child td { border-bottom: none; }
  .swipe-hint { display: none; font-size: 12px; color: var(--text-tertiary); margin: -16px 0 24px; text-align: center; }

  /* diagrams: keep labels readable on phones by swiping instead of shrinking */
  .diagram-wrapper { overflow-x: auto; -webkit-overflow-scrolling: touch; }

  /* references */
  .ref-group { font-size: 13px; font-weight: 500; color: var(--text-tertiary); text-transform: uppercase;
               letter-spacing: 1px; margin: 28px 0 10px; }
  .refs { list-style: none; padding: 8px 24px !important; background: var(--bg-card);
          border: 0.5px solid var(--border); border-radius: 12px; }
  .refs li { font-size: 14px; line-height: 1.55; padding: 10px 0; margin: 0;
             border-bottom: 0.5px solid var(--border); }
  .refs li:last-child { border-bottom: none; }
  .refs li:target { background: var(--accent-amber-bg); border-radius: 6px; padding-left: 8px; padding-right: 8px; }
  .ref-id { font-family: ui-monospace, monospace; font-size: 0.85em; font-weight: 600; color: var(--accent-purple); margin-right: 4px; }
  .history { font-size: 14px; color: var(--text-secondary); }

  @media (max-width: 640px) {
    .diagram-wrapper { padding: 16px; }
    .diagram-wrapper svg { min-width: 560px; }
    .swipe-hint { display: block; }
    .refs { padding: 4px 16px !important; }
  }
"""


# ── Markdown-level and string-level steps ────────────────────────────────────


def short_page_css() -> str:
    """Reuse the short page's stylesheet so both pages look like one site."""
    page = SHORT_PAGE.read_text(encoding="utf-8")
    m = re.search(r"<style>(.*?)</style>", page, re.S)
    if not m:
        raise SystemExit(f"No <style> block found in {SHORT_PAGE.name}")
    return m.group(1)


def short_page_diagrams() -> list[str]:
    """The short page's three figures (architecture, bill lifecycle, capture defense)."""
    soup = BeautifulSoup(SHORT_PAGE.read_text(encoding="utf-8"), "html.parser")
    return [str(d) for d in soup.select("div.diagram-wrapper")]


def slugify(text: str) -> str:
    s = re.sub(r"<[^>]+>", "", text)
    s = html.unescape(s).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "section"


def autolink_urls(md: str) -> str:
    """Wrap bare URLs in <...> so Markdown links them; trailing punctuation stays text."""
    def repl(m: re.Match) -> str:
        url, tail = m.group(0), ""
        while url and url[-1] in ".,;:)":
            tail, url = url[-1] + tail, url[:-1]
        return f"<{url}>{tail}"
    return re.sub(r"(?<![<(\"'])https?://[^\s<>]+", repl, md)


LIST_ITEM = re.compile(r"^\s*([-*+]|\d+\.)\s+")


def separate_lists(md: str) -> str:
    """Python-Markdown needs a blank line before a list; GitHub doesn't, and the
    paper relies on GitHub's leniency ("This is **not**:" directly followed by
    "- item"). Insert the blank line so those lists don't fuse into a paragraph."""
    out: list[str] = []
    for line in md.splitlines():
        prev = out[-1] if out else ""
        if (LIST_ITEM.match(line) and prev.strip() and not LIST_ITEM.match(prev)
                and not prev.startswith((" ", "\t")) and not prev.lstrip().startswith("|")):
            out.append("")
        out.append(line)
    return "\n".join(out) + "\n"


def add_heading_ids(body: str) -> str:
    seen: set[str] = set()

    def repl(m: re.Match) -> str:
        level, inner = m.group(1), m.group(2)
        slug = base = slugify(inner)
        n = 2
        while slug in seen:
            slug, n = f"{base}-{n}", n + 1
        seen.add(slug)
        return f'<h{level} id="{slug}">{inner}</h{level}>'

    return re.sub(r"<h([23])>(.*?)</h\1>", repl, body)


def link_citations(body: str) -> str:
    body = re.sub(rf"<li>\[({CITE_ID})\]", r'<li id="ref-\1"><span class="ref-id">[\1]</span>', body)
    body = re.sub(rf'(?<!class="ref-id">)\[({CITE_ID})\]', r'<a class="cite" href="#ref-\1">[\1]</a>', body)

    def link_group(m: re.Match) -> str:  # "[R17, R18]" -> "[R17, R18]" with each id linked
        ids = re.split(r"\s*([,;])\s*", m.group(1))
        out = "".join(f'<a class="cite" href="#ref-{t}">{t}</a>' if re.fullmatch(CITE_ID, t) else f"{t} "
                      for t in ids)
        return f"[{out}]"

    body = re.sub(rf"\[({CITE_ID}(?:\s*[,;]\s*{CITE_ID})+)\]", link_group, body)

    def link_cell(m: re.Match) -> str:  # table cells cite bare ids: "R1, R2; stall: R3"
        cell = re.sub(rf'(?<![\w#-])({CITE_ID})(?![\w])', r'<a class="cite" href="#ref-\1">\1</a>', m.group(2))
        return m.group(1) + cell + m.group(3)

    return re.sub(r"(<td>)(.*?)(</td>)", link_cell, body, flags=re.S)


def wrap_tables(body: str) -> str:
    return re.sub(
        r"(<table>.*?</table>)",
        r'<div class="table-wrap">\1</div><p class="swipe-hint">Swipe the table sideways to see every column →</p>',
        body, flags=re.S,
    )


# ── DOM helpers ──────────────────────────────────────────────────────────────


class Page:
    def __init__(self, soup: BeautifulSoup):
        self.soup = soup

    def new(self, name: str, cls: str | None = None, text: str | None = None, **attrs) -> Tag:
        t = self.soup.new_tag(name, attrs=attrs)
        if cls:
            t["class"] = cls.split()
        if text is not None:
            t.string = text
        return t

    def frag(self, markup: str) -> list:
        return list(BeautifulSoup(markup, "html.parser").contents)


def section_nodes(head: Tag) -> list[Tag]:
    """Siblings after a heading up to the next heading of the same or higher level."""
    stops = {"h2"} if head.name == "h2" else {"h2", "h3"}
    out = []
    for el in head.next_siblings:
        if isinstance(el, Tag) and el.name in stops:
            break
        if isinstance(el, Tag) and el.get("class") and "section-eyebrow" in el["class"]:
            break
        out.append(el)
    return [n for n in out if isinstance(n, Tag)]


def h2_sections(article: Tag, prefix: str) -> list[Tag]:
    return [h for h in article.find_all("h2") if h.get("data-title", h.get_text()).startswith(prefix)]


def bold_lead(p: Tag) -> Tag | None:
    """The <strong> a paragraph starts with ("**H1. Title.** text"), if any."""
    if p.name != "p":
        return None
    first = next((c for c in p.contents if not (isinstance(c, NavigableString) and not c.strip())), None)
    return first if isinstance(first, Tag) and first.name == "strong" else None


def split_lead(p: Tag) -> tuple[str, str]:
    """(title text, remaining inner html) for a bold-lead paragraph."""
    strong = bold_lead(p)
    title = strong.decode_contents().strip()
    rest = copy.copy(p)
    rest_strong = bold_lead(rest)
    rest_strong.extract()
    return title, rest.decode_contents().strip()


def badge_markup(text: str) -> str:
    """'(v1.2)' -> 'Updated in v1.2'; '(v1.1, new)' / '(new)' -> 'New in v1.1'."""
    m = re.search(r"v(\d+\.\d+)", text)
    ver = m.group(1) if m else "1.1"  # bare "(new)" markers date from v1.1
    new = "new" in text.lower()
    label = f"New in v{ver}" if new else f"Updated in v{ver}"
    return f'<span class="v11{" new" if new else ""}">{label}</span>'


def strip_title(title: str) -> tuple[str, str]:
    """'H1. Legitimacy.' -> ('Legitimacy', badge); also lifts '(new)' into a badge."""
    badge = ""
    m = re.search(r"\s*\((new|v1\.1[^)]*)\)\s*", title, re.I)
    if m:
        badge = badge_markup(m.group(1))
        title = title[:m.start()] + title[m.end():]
    title = re.sub(r"^\s*(H\d+|\d+)\.\s*", "", title).strip().rstrip(".").strip()
    return title, badge


def group_consecutive(page: Page, nodes: list[Tag], wrapper_cls: str) -> None:
    """Wrap runs of adjacent card nodes in one grid container."""
    runs: list[list[Tag]] = []
    for n in nodes:
        if runs and runs[-1][-1].next_sibling is not None and _next_tag(runs[-1][-1]) is n:
            runs[-1].append(n)
        else:
            runs.append([n])
    for run in runs:
        wrap = page.new("div", wrapper_cls)
        run[0].insert_before(wrap)
        for n in run:
            wrap.append(n.extract())


def _next_tag(el: Tag) -> Tag | None:
    sib = el.next_sibling
    while sib is not None and not isinstance(sib, Tag):
        sib = sib.next_sibling
    return sib


def card(page: Page, kind: str, num: str, title_html: str, desc_html: str) -> Tag:
    c = page.new("div", f"stat-card {kind}".strip())
    c.append(page.new("div", "stat-card-num", num))
    if title_html:
        t = page.new("div", "stat-card-title")
        t.extend(page.frag(title_html))
        c.append(t)
    d = page.new("div", "stat-card-desc")
    d.extend(page.frag(desc_html))
    c.append(d)
    return c


# ── restyling passes (one per recognised pattern) ────────────────────────────


def restyle_badges(page: Page, article: Tag) -> None:
    """*(v1.1)* / *(v1.1, new)* markers become small pills. Longer notes such as
    *(v1.1: v1.0 said X; that was removed.)* keep their full text beside the pill."""
    for em in article.find_all("em"):
        txt = em.get_text().strip()
        if not re.match(r"\(\s*v\d+\.\d+\b", txt) or not txt.endswith(")"):
            continue
        m = re.match(r"\(\s*(v\d+\.\d+)\s*[:,;—-]?\s*(.*)\)$", txt, re.S)
        ver, note = (m.group(1), m.group(2).strip()) if m else ("v1.1", "")
        if len(note) <= 12:  # "(v1.2)", "(v1.1, new)"
            em.replace_with(*page.frag(badge_markup(txt)))
        else:
            inner = em.decode_contents().strip()
            inner = re.sub(r"^\(\s*v\d+\.\d+\s*[:,;—-]?\s*", "", inner)
            inner = re.sub(r"\)\s*$", "", inner)
            em.replace_with(*page.frag(f'{badge_markup(ver)} <em class="v11-note">{inner}</em>'))


def restyle_kv_labels(page: Page, scope: Tag) -> None:
    """*Hypothesis:* / *Qualification:* lead-ins become small section labels."""
    for em in scope.find_all("em"):
        txt = em.get_text().strip()
        if txt.endswith(":") and len(txt.split()) <= 3:
            em.replace_with(page.new("span", "kv", txt.rstrip(":")))


def restyle_hero(page: Page, article: Tag, n_sources: int) -> None:
    h1 = article.find("h1")
    nodes = []
    for el in h1.next_siblings:
        if isinstance(el, Tag):
            if el.name in ("h2", "hr"):
                if el.name == "hr":
                    nodes.append(el)
                break
            nodes.append(el)
    paras = [n for n in nodes if n.name == "p"]
    tagline = re.sub(r"^\s*Version\s+[\d.]+\s*[—-]\s*", "", paras[0].get_text()).strip() if paras else ""
    note_html = paras[1].decode_contents() if len(paras) > 1 else ""
    # An optional dateline such as "Version 1.3, 11 November 2026".
    date = next((m.group(1) for p in paras[2:]
                 if (m := re.fullmatch(r"\s*Version\s+[\d.]+,\s*(.+?)\s*", p.get_text()))), "")

    hero = page.new("div", "hero")
    eyebrow = f"The full paper · Version {VERSION}" + (f" · {date}" if date else "")
    hero.append(page.new("div", "hero-eyebrow", eyebrow))
    hero.append(page.new("h1", None, "AI Avatar Democracy"))
    hero.append(page.new("p", "hero-tagline", tagline.rstrip(".") + "."))
    meta = page.new("div", "hero-meta")
    meta.append(page.new("span", "hero-meta-dot"))
    meta.append(page.new("span", None, f"Red-team reviewed and claims-audited · {n_sources} sources"))
    hero.append(meta)
    if note_html:
        note = page.new("p", "hero-note")
        note.extend(page.frag(note_html))
        hero.append(note)
    h1.replace_with(hero)
    for n in nodes:
        n.decompose()


def restyle_eyebrows(page: Page, article: Tag) -> list[tuple[str, str, str]]:
    """'Part 2A: Related Work' -> eyebrow 'Part 02A' + heading 'Related Work'. Returns TOC rows."""
    toc = []
    for h2 in article.find_all("h2"):
        full = h2.get_text().strip()
        h2["data-title"] = full
        m = re.match(r"Part (\d+)([A-Z]?):\s*(.*)", full)
        a = re.match(r"Appendix ([A-Z]):\s*(.*)", full)
        if m:
            num, eyebrow, title = f"{int(m.group(1)):02d}{m.group(2)}", f"Part {int(m.group(1)):02d}{m.group(2)}", m.group(3)
        elif a:
            num, eyebrow, title = a.group(1), f"Appendix {a.group(1)}", a.group(2)
        else:
            num, eyebrow, title = "·", None, full
        h2.string = title
        if eyebrow:
            h2.insert_before(page.new("div", "section-eyebrow", eyebrow))
        toc.append((h2["id"], num, title))
    return toc


def restyle_is_isnt(page: Page, article: Tag) -> None:
    h3 = next((h for h in article.find_all("h3") if "is and isn" in h.get_text()), None)
    if not h3:
        return
    nodes = section_nodes(h3)
    lists = [n for n in nodes if n.name == "ul"]
    if len(lists) < 2:
        return
    grid = page.new("div", "card-grid")
    for ul, (kind, label) in zip(lists[:2], [("limitation", "THIS IS NOT"), ("", "THIS IS")]):
        c = page.new("div", f"stat-card {kind}".strip())
        c.append(page.new("div", "stat-card-num", label))
        c.append(copy.copy(ul))
        grid.append(c)
    nodes[0].insert_before(grid)
    for n in nodes:
        if n.name in ("ul", "p") and (n.name == "ul" or re.fullmatch(r"This (is )?.*:", n.get_text().strip())):
            n.decompose()


def restyle_lead_cards(page: Page, article: Tag, prefix: str, kind: str, label: str,
                       intro_callout: bool = False) -> None:
    """Bold-lead paragraphs in a Part become numbered cards."""
    for h2 in h2_sections(article, prefix):
        nodes = section_nodes(h2)
        if intro_callout and nodes and nodes[0].name == "p" and not bold_lead(nodes[0]):
            call = page.new("div", "callout")
            call.append(copy.copy(nodes[0]))
            nodes[0].replace_with(call)
        cards, i = [], 0
        for n in section_nodes(h2):
            if n.name == "p" and bold_lead(n) and n.parent is h2.parent:
                i += 1
                raw_title, rest = split_lead(n)
                m = re.match(r"\s*(H\d+)\.", raw_title)
                num = f"{m.group(1)} · {label}" if m else f"{label} {i}"
                title, badge = strip_title(raw_title)
                c = card(page, kind, num.upper(), f"{title} {badge}".strip(), rest)
                restyle_kv_labels(page, c)
                n.replace_with(c)
                cards.append(c)
        if cards:
            group_consecutive(page, cards, "card-stack")


def restyle_design_decisions(page: Page, article: Tag, figures: dict[str, str]) -> None:
    for h2 in h2_sections(article, "Part 5"):
        h3s = [n for n in section_nodes(h2) if n.name == "h3"]
        h3s = [h for h in h2.find_next_siblings("h3")]
        h3s = [h for h in h3s if h2_of(h) is h2]
        for h3 in h3s:
            nodes = section_nodes(h3)
            lists = [n for n in nodes if n.name in ("ol", "ul")]
            if not lists:
                continue
            box = page.new("div", "design-category", id=h3.get("id"))
            box.append(page.new("div", "design-category-title", h3.get_text().strip()))
            for n in nodes:
                if n.name in ("ol", "ul"):
                    start = int(n.get("start", 1))
                    for k, li in enumerate(n.find_all("li", recursive=False)):
                        num = f"{start + k:02d}" if n.name == "ol" else "+"
                        row = page.new("div", "design-item")
                        row.append(page.new("div", "design-item-num", num))
                        txt = page.new("div", "design-item-text")
                        txt.extend(page.frag(li.decode_contents()))
                        row.append(txt)
                        box.append(row)
                else:
                    box.append(copy.copy(n))
            h3.replace_with(box)
            for n in nodes:
                n.decompose()
            for key, fig in figures.items():
                if key.lower() in box.find("div", "design-category-title").get_text().lower():
                    box.insert_after(*page.frag(fig))


def h2_of(el: Tag) -> Tag | None:
    prev = el.find_previous("h2")
    return prev


def restyle_problems(page: Page, article: Tag) -> None:
    tiers = {"serious": ("serious", "⚠ Serious problems"),
             "important": ("important", "Important problems"),
             "open": ("open", "Open design questions")}
    for h2 in h2_sections(article, "Part 6"):
        for h3 in [h for h in h2.find_next_siblings("h3") if h2_of(h) is h2]:
            key = next((k for k in tiers if h3.get_text().lower().startswith(k)), None)
            if not key:
                continue
            kind, title = tiers[key]
            nodes = section_nodes(h3)
            box = page.new("div", f"problem-tier {kind}", id=h3.get("id"))
            box.append(page.new("div", "problem-tier-title", title))
            plist = page.new("ul", "problem-list")
            for n in nodes:
                if n.name == "p" and bold_lead(n):
                    raw_title, rest = split_lead(n)
                    t, badge = strip_title(raw_title)
                    li = page.new("li")
                    li.extend(page.frag(f"<strong>{t} {badge}</strong>{rest}"))
                    plist.append(li)
                elif n.name in ("ul", "ol"):
                    for li in n.find_all("li", recursive=False):
                        plist.append(copy.copy(li))
                else:
                    box.append(copy.copy(n))
            box.append(plist)
            h3.replace_with(box)
            for n in nodes:
                n.decompose()


def restyle_framings(page: Page, article: Tag) -> None:
    """Part 2B: the author's premise as a warning call-out, each framing as a card
    whose *The claim.* / *Defense.* lead-ins become labels."""
    for h2 in h2_sections(article, "Part 2B"):
        for h3 in [h for h in h2.find_next_siblings("h3") if h2_of(h) is h2]:
            title = h3.get_text().strip()
            nodes = section_nodes(h3)
            if "premise" in title.lower():
                box = page.new("div", "callout warn", id=h3.get("id"))
                box.append(page.new("strong", None, title))
                for n in nodes:
                    box.append(n.extract())
                h3.replace_with(box)
            elif title.lower().startswith("framing"):
                m = re.match(r"(Framing [A-Z])\s*:\s*(.*)", title)
                label, heading = (m.group(1), m.group(2)) if m else ("Framing", title)
                c = page.new("div", "stat-card hypothesis framing", id=h3.get("id"))
                c.append(page.new("div", "stat-card-num", label.upper()))
                c.append(page.new("div", "stat-card-title", heading))
                desc = page.new("div", "stat-card-desc")
                for n in nodes:
                    lead = n.find("em") if n.name == "p" else None
                    if lead is not None and lead is next((x for x in n.contents if not (isinstance(x, NavigableString) and not x.strip())), None):
                        txt = lead.get_text().strip()
                        if txt.endswith((".", ":")) and len(txt.split()) <= 4:
                            lead.replace_with(page.new("span", "kv", txt.rstrip(".:")))
                    desc.append(n.extract())
                c.append(desc)
                h3.replace_with(c)


def restyle_scenarios(page: Page, article: Tag) -> None:
    for h2 in h2_sections(article, "Part 7"):
        nodes = section_nodes(h2)
        if nodes and nodes[0].name == "p":
            call = page.new("div", "callout warn")
            call.append(copy.copy(nodes[0]))
            nodes[0].replace_with(call)


def restyle_timeline(page: Page, article: Tag) -> None:
    h3 = next((h for h in article.find_all("h3") if "timeline" in h.get_text().lower()), None)
    if not h3:
        return
    nodes = section_nodes(h3)
    for i, n in enumerate(nodes):
        lis = n.find_all("li", recursive=False) if n.name == "ul" else []
        if lis and all(bold_lead_li(li) for li in lis):
            tl = page.new("div", "timeline")
            for li in lis:
                strong = bold_lead_li(li)
                period = strong.get_text().strip().rstrip(":")
                strong.extract()
                item = page.new("div", "timeline-item")
                item.append(page.new("div", "timeline-period", period))
                desc = page.new("div", "timeline-desc")
                desc.extend(page.frag(li.decode_contents().strip()))
                item.append(desc)
                tl.append(item)
            n.replace_with(tl)
        elif n.name == "p" and bold_lead(n) and "kill" in bold_lead(n).get_text().lower():
            title, rest = split_lead(n)
            box = page.new("div", "problem-tier serious")
            box.append(page.new("div", "problem-tier-title", "⛔ " + BeautifulSoup(title, "html.parser").get_text().rstrip(".")))
            if rest:
                p = page.new("p")
                p.extend(page.frag(rest))
                box.append(p)
            nxt = nodes[i + 1] if i + 1 < len(nodes) else None
            if nxt is not None and nxt.name == "ul":
                ul = page.new("ul", "problem-list")
                ul.extend([copy.copy(li) for li in nxt.find_all("li", recursive=False)])
                box.append(ul)
                nxt.decompose()
            n.replace_with(box)


def bold_lead_li(li: Tag) -> Tag | None:
    first = next((c for c in li.contents if not (isinstance(c, NavigableString) and not c.strip())), None)
    return first if isinstance(first, Tag) and first.name == "strong" else None


def restyle_not_claimed(page: Page, article: Tag) -> None:
    for h2 in h2_sections(article, "Part 9"):
        nodes = section_nodes(h2)
        ul = next((n for n in nodes if n.name == "ul"), None)
        if ul is not None:
            grid = page.new("div", "card-grid")
            for li in ul.find_all("li", recursive=False):
                c = page.new("div", "stat-card limitation")
                c.append(page.new("div", "stat-card-num", "NOT CLAIMED"))
                d = page.new("div", "stat-card-desc")
                d.extend(page.frag(li.decode_contents()))
                c.append(d)
                grid.append(c)
            ul.replace_with(grid)
        for n in section_nodes(h2):
            if n.name == "p" and n.get_text().strip().lower().startswith("the honest claim"):
                call = page.new("div", "callout")
                call.append(copy.copy(n))
                n.replace_with(call)


def restyle_invitation(page: Page, article: Tag) -> None:
    for h2 in h2_sections(article, "Part 10"):
        nodes = section_nodes(h2)
        box = page.new("div", "invitation")
        eyebrow = _prev_tag(h2)
        h2.insert_before(box)
        if eyebrow is not None and "section-eyebrow" in eyebrow.get("class", []):
            box.append(eyebrow.extract())  # keep "Part 10" inside the purple box
        box.append(h2.extract())
        for n in nodes:
            box.append(n.extract())
        box.append(page.new("div", "version-badge", f"v{VERSION} · Working document"))
        back = page.new("div", "back-short")
        back.append(page.new("a", None, "← Back to the short version", href="ai_avatar_democracy_v1.0.html"))
        box.append(back)


def restyle_references(page: Page, article: Tag) -> None:
    for ul in article.find_all("ul"):
        if ul.find("li", id=re.compile(r"^ref-")):
            ul["class"] = ["refs"]
            prev = _prev_tag(ul)
            if prev is not None and prev.name == "p" and bold_lead(prev) and len(prev.get_text()) < 80:
                prev.replace_with(page.new("div", "ref-group", prev.get_text().strip()))
    for h2 in h2_sections(article, "Appendix B"):
        for n in section_nodes(h2):
            if n.name == "ul":
                n["class"] = ["history"]


def _prev_tag(el: Tag) -> Tag | None:
    sib = el.previous_sibling
    while sib is not None and not isinstance(sib, Tag):
        sib = sib.previous_sibling
    return sib


def insert_figure_after_h3(page: Page, article: Tag, h3_text: str, fig: str) -> None:
    h3 = next((h for h in article.find_all("h3") if h3_text.lower() in h.get_text().lower()), None)
    if h3 is None:
        return
    nodes = section_nodes(h3)
    (nodes[-1] if nodes else h3).insert_after(*page.frag(fig))


def add_diagram_hints(page: Page, article: Tag) -> None:
    for d in article.select("div.diagram-wrapper"):
        d.insert_after(page.new("p", "swipe-hint", "Swipe the diagram sideways to see all of it →"))


def build_toc(page: Page, article: Tag, toc: list[tuple[str, str, str]]) -> None:
    box = page.new("div", "toc")
    box.append(page.new("div", "toc-title", "Contents"))
    ul = page.new("ul", "toc-list")
    for slug, num, title in toc:
        li = page.new("li")
        a = page.new("a", href=f"#{slug}")
        a.append(page.new("span", "toc-num", num))
        a.append(title)
        li.append(a)
        ul.append(li)
    box.append(ul)
    first_eyebrow = article.find("h2")
    article.find("div", "hero").insert_after(box)


# ── build ────────────────────────────────────────────────────────────────────


def build() -> None:
    md_text = separate_lists(autolink_urls(SOURCE.read_text(encoding="utf-8")))
    body = markdown.markdown(md_text, extensions=["tables", "sane_lists"])
    body = add_heading_ids(body)
    body = link_citations(body)
    body = wrap_tables(body)

    soup = BeautifulSoup(f'<article class="paper">{body}</article>', "html.parser")
    page = Page(soup)
    article = soup.article
    n_sources = len(article.find_all("li", id=re.compile(r"^ref-")))
    fig_arch, fig_lifecycle, fig_capture = (short_page_diagrams() + ["", "", ""])[:3]

    restyle_badges(page, article)
    restyle_hero(page, article, n_sources)
    toc = restyle_eyebrows(page, article)
    restyle_is_isnt(page, article)
    restyle_framings(page, article)
    insert_figure_after_h3(page, article, "The basic design", fig_arch)
    restyle_lead_cards(page, article, "Part 1", "", "Problem")
    restyle_lead_cards(page, article, "Part 3", "hypothesis", "Hypothesis", intro_callout=True)
    restyle_lead_cards(page, article, "Part 4", "limitation-full", "Limitation")
    restyle_design_decisions(page, article, {"Bill lifecycle": fig_lifecycle,
                                             "Maintainer governance": fig_capture})
    restyle_problems(page, article)
    restyle_scenarios(page, article)
    restyle_timeline(page, article)
    restyle_not_claimed(page, article)
    restyle_invitation(page, article)
    restyle_references(page, article)
    add_diagram_hints(page, article)
    build_toc(page, article, toc)
    for h2 in article.find_all("h2"):
        del h2["data-title"]

    page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI Avatar Democracy — Full White Paper (v{VERSION})</title>
<meta name="description" content="The full v{VERSION} white paper: related work, red-team and claims-audit revisions, and an annotated reference list.">
<!-- GENERATED by docs/build_white_paper.py from {SOURCE.name} — edit the Markdown, then re-run. -->
<style>{short_page_css()}{EXTRA_CSS}</style>
</head>
<body>
<div class="container">
<div class="topbar">
  <a href="ai_avatar_democracy_v1.0.html">← Short version</a>
  <span class="version">v{VERSION} · full paper</span>
</div>
{article}
</div>
</body>
</html>
"""
    OUTPUT.write_text(page_html, encoding="utf-8")
    count = lambda cls: len(soup.select(cls))
    print(f"Wrote {OUTPUT.name}: {len(toc)} parts, {n_sources} references, "
          f"{count('a.cite')} citation links, {count('div.stat-card')} cards, "
          f"{count('div.design-item')} design decisions, {count('div.problem-tier')} problem boxes, "
          f"{count('div.timeline-item')} timeline steps, {count('div.diagram-wrapper')} diagrams, "
          f"{count('span.v11')} version badges")


if __name__ == "__main__":
    build()
