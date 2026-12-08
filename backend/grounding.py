"""
Quote checks and untrusted-text fences for bill analysis.

The model is asked for a verbatim quote on every section summary, red flag,
and beneficiary claim. After the call, each quote is accepted only if it
occurs in the source bill. A failed check is marked ungrounded. Callers
keep the claim in the API and leave it out of anything that votes.

A fence is not a sandbox. See the README limits.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any


BILL_DATA_BEGIN = "<<<BILL_DATA>>>"
BILL_DATA_END = "<<<END_BILL_DATA>>>"
ANALYSIS_DATA_BEGIN = "<<<ANALYSIS_DATA>>>"
ANALYSIS_DATA_END = "<<<END_ANALYSIS_DATA>>>"

# A quote shorter than this is a fragment, not a ground. Length counts an
# allowlist after NFKC: letters, numbers, punctuation, and symbols.
# Combining marks, format characters, whitespace, variation selectors, and
# blank fillers do not count. Punctuation whose Unicode name matches *FILLER
# (including the numbered FILLER-1 form) does not count either. Runs of the
# same punctuation or symbol collapse, and at least MIN_QUOTE_ALNUM of the
# counted characters must be letters or digits. The check runs only after the
# raw quote is found in the bill, so a short string that is not in the source
# is still reported as missing.
MIN_QUOTE_CHARS = 40
MIN_QUOTE_ALNUM = 20
# Title quotes only. A short official name such as a Norwegian statute title
# is under the section floor. Section quotes keep MIN_QUOTE_CHARS.
MIN_TITLE_CHARS = 20
MIN_TITLE_ALNUM = 12
# Under the character floor, a quote still has to be a real provision. Three
# letter-words keeps "§ 38 syvende ledd oppheves." and "Przepisy art. 44
# stosuje się odpowiednio." A list number ("2.") or a heading label
# ("Art. 2.", "Sec. 2.", "Del III") does not. A phrase that is not itself a
# sentence still needs two words that are not labels, function words, or
# legal boilerplate, so "final and conclusive" counts and "The Secretary
# shall" does not. Polish and Norwegian function words, and entry-into-force
# or penalty boilerplate, are chosen from the bill language. An unknown
# language uses every list, which is the stricter check.
MIN_SHORT_QUOTE_WORDS = 3
MIN_PHRASE_CONTENT_WORDS = 2

# Blank characters that sit in letter or symbol categories and would otherwise
# count. Variation selectors are checked by code point as well as category.
_BLANK_FILLERS = frozenset(
    {
        "\u034f",  # combining grapheme joiner
        "\u115f",  # hangul choseong filler
        "\u1160",  # hangul jungseong filler
        "\u2800",  # braille pattern blank
        "\u3164",  # hangul filler
        "\uffa0",  # halfwidth hangul filler
        "\U00013441",  # egyptian hieroglyph full blank (Lo, but draws nothing)
        "\U00013442",  # egyptian hieroglyph half blank
    }
)

# Applied after NFKC, and only for matching. The length floor uses NFKC too.
# Each value is the folded replacement. Ligatures expand; the rest are 1:1.
# NFKC already expands the ligatures and turns NBSP into a space; the entries
# stay so a character that arrives un-normalized still folds.
_MATCH_FOLD = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201a": "'",
    "\u201b": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u201e": '"',
    "\u201f": '"',
    "\u2010": "-",  # hyphen
    "\u2011": "-",  # non-breaking hyphen
    "\u2012": "-",  # figure dash
    "\u2013": "-",  # en dash
    "\u2014": "-",  # em dash
    "\u2015": "-",  # horizontal bar
    "\u2212": "-",  # minus
    "\u00a0": " ",
    "\u202f": " ",
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    # Long s + t is a historical s, so the quote's modern spelling is "st".
    "\ufb05": "st",
    "\ufb06": "st",
    # Dutch digraph. Not a letter in French or Norwegian.
    "\u0132": "IJ",
    "\u0133": "ij",
}

# U+0152 Œ and U+0153 œ are intentionally absent. French treats œ as a letter
# (cœur, œuvre), and Unicode does not decompose it. Norwegian romanizes ø,
# a different letter, as "oe". Folding œ to oe would blur both. NFKC leaves
# them in place; this set refuses a compatibility expansion if one appears.
_NFKC_KEEP = frozenset("\u0152\u0153")

# A quote may stand in for a gap with "..." or "…". NFKC turns "…" into "...".
# Each fragment has to be long enough that a chain of single words cannot
# ground, and the gap between fragments is capped so two distant sentences
# cannot be stitched into one quote.
MIN_ELLIPSIS_FRAGMENT_CHARS = 12
MIN_ELLIPSIS_FRAGMENT_ALNUM = 8
MAX_ELLIPSIS_GAP = 800
_ELLIPSIS = re.compile(r"\.{3,}")

# A table of contents is a dense run of headings with almost no prose between
# them, near the top of the bill. Four headings is enough to tell a contents
# list from two real sections that happen to be short. The gap is the
# stripped text between the end of the heading line and the next heading.
_TOC_MIN_RUN = 4
_TOC_MAX_GAP = 120
_TOC_TOP_WINDOW = 25_000
# Prose that beats a contents line. A wrapped contents continuation is short;
# the body occurrence has to be longer than that by a sentence's worth.
_TOC_BODY_MIN = 24

TRUNCATION_MARKER = "\n\n[BILL TRUNCATED FOR LENGTH]"

SIGNIFICANCE = {"high", "medium", "low"}
SEVERITY = {"high", "medium", "low"}
FLAG_TYPES = {
    "buried_provision",
    "broad_delegation",
    "definition_change",
    "asymmetric_sunset",
    "hidden_funding",
    "cross_reference",
    "vague_language",
    "exemption",
    "retroactive_effect",
    "severability_risk",
}

_BENEFICIARY_GROUPS = ("benefits", "costs", "regulated")
_METADATA_ENUMS = {"complexity", "your_confidence"}

# A heading at the start of a line. "SECRETARY" does not match: a digit is required.
# US headings stay case-insensitive and at column 0, which is how govinfo prints
# them. Norwegian § / §§ and Polish Art. / ust. / pkt. may be indented. Art. is
# case-sensitive so a wrapped cross-reference ("art. 11 ustawy") is not a heading.
# A singular § line is a heading when it has a period ("§ 6."), a capitalized
# title ("§ 1 Formål"), or the marker alone ends the line. A bare "§ N" with
# no period and no title is not a heading when the previous line does not end
# a sentence and the next line continues in lowercase. "§§" is a cross-reference
# in Norwegian text: "§§ 3" alone on a line does not open a section. "§§ 4 til 6."
# still does, because the line is the heading, not a wrapped number.
# Bare "1." and "1)" lines are not in this pattern. They are ust./pkt. only inside
# an Art. span, so a Norwegian numbered list does not open a section.
# A Norwegian amendment instruction on its own line is a heading:
# "§ 15 annet ledd skal lyde:", "§ 34 d skal lyde:", "§ 42 nytt annet ledd skal lyde:",
# "§ 37 a oppheves.", "§ 38 syvende ledd oppheves."
# A quoted inserted article ("„Art. 44a.") is a heading nested in the amending article.
# A parenthesis right after the number is a cross-reference that wrapped
# onto its own line ("Section 235(c) of the …"), not a bill heading.
# The lookahead also rejects a leftover digit, so the number cannot shrink
# just to step off the parenthesis.
_US_HEADING = (
    r"(?i:sec(?:tion)?\.?\s+\d+[a-z0-9-]*|title\s+(?:[ivxlc]+|\d+))(?![\d(])[^\n]*"
)
_ORDINAL = (
    r"første|andre|annet|tredje|fjerde|femte|sjette|syvende|sjuende|åttende|niende|tiende"
)
_LEDD_PHRASE = (
    rf"(?:nytt[ \t]+)?(?:{_ORDINAL})(?:[ \t]+og[ \t]+(?:{_ORDINAL}))?[ \t]+ledd"
)
_AMENDMENT_NUM = r"\d+(?:[a-zA-Z](?![A-Za-zÆØÅæøå])|[ \t]+[a-zA-Z](?![A-Za-zÆØÅæøå]))?"
_AMENDMENT_HEADING = (
    rf"§[ \t]*{_AMENDMENT_NUM}(?:[ \t]+{_LEDD_PHRASE})?"
    rf"[ \t]*(?:skal[ \t]+lyde[ \t]*:|oppheves\.)[ \t]*"
)
# Optional "N" or "N til M" / "N og M" after the section sign.
_PARA_RANGE = r"[ \t]*\d+[a-zA-Z]?(?:[ \t]*(?:til|og|–|-)[ \t]*\d+[a-zA-Z]?)*"
# Plural §§ opens a section only with a period or a capitalized title on that
# line. A line that is only "§§ 3" is a wrapped cross-reference.
_PLURAL_HEADING = rf"§§(?:{_PARA_RANGE})?[ \t]*(?:\.[^\n]*|(?=[A-ZÆØÅ])[^\n]*)"
# Singular § also allows the marker to end the line. A bare "§ N" is removed
# later when the surrounding lines show it is a continuation.
_SINGULAR_HEADING = rf"§{_PARA_RANGE}[ \t]*(?:\.[^\n]*|(?=[A-ZÆØÅ])[^\n]*|(?=\n|$))"
_PARA_HEADING = rf"(?P<paragraph_line>(?:{_PLURAL_HEADING}|{_SINGULAR_HEADING}))"
_BARE_SINGULAR_SECTION = re.compile(r"^§[ \t]*\d+[a-zA-Z]?[ \t]*$")
_SENTENCE_END = re.compile(r"[.?!][\"'»”)\]]*$")
_HEADING = re.compile(
    rf"(?m)^(?:(?P<us>{_US_HEADING})"
    rf"|[ \t]*(?:{_PARA_HEADING}"
    rf"|(?P<amendment>{_AMENDMENT_HEADING})"
    rf"|(?P<art>[„“\"«]*Art\.\s*\d+[a-zA-Z]?\b[^\n]*)"
    rf"|(?P<ust>ust\.\s*\d+[a-zA-Z]?\b[^\n]*)"
    rf"|(?P<pkt>pkt\.?\s*\d+[a-zA-Z]?\b[^\n]*)))"
)
_PART_LINE = re.compile(r"(?m)^[ \t]*(?:Del[ \t]+)?(?P<roman>[IVXLC]+)[ \t]*$")
_PART_INTRO = re.compile(r"^(?:I[ \t]+lov\b|Endringene\b|\d+\.\s)")
# The quoted article after one of these is the text being inserted, not a new
# heading. "w brzmieniu:" and "otrzymuje brzmienie:" introduce it.
_INSERTION_LEAD = re.compile(
    r"(?:w[ \t]+brzmieniu|otrzymuje[ \t]+brzmienie)[ \t]*:[ \t]*\Z",
    re.IGNORECASE,
)
_INSERTED_ART = re.compile(
    r"(?:w[ \t]+brzmieniu|otrzymuje[ \t]+brzmienie)[ \t]*:[ \t]*\s*"
    r"[„“\"«]*Art\.[ \t]*(\d+[a-zA-Z]?)\b",
    re.IGNORECASE,
)
_CITATION_PAREN = re.compile(r"\s*\([^()]*\)")
_ROMAN_OK = re.compile(r"^(?:X{0,3})(?:IX|IV|V?I{0,3})$")
_JUSTIFICATION = re.compile(r"(?m)^[ \t]*UZASADNIENIE[ \t]*$")
_SKAL_LYDE = re.compile(r"skal[ \t]+lyde\s*:?\s*$", re.IGNORECASE)
_LEADING_QUOTES = re.compile(r"^[„“\"«»”‘’`']+")
_LEDD_AFTER = re.compile(rf"\s+((?:nytt\s+)?(?:{_ORDINAL})(?:\s+og\s+(?:{_ORDINAL}))?\s+ledd)\b", re.IGNORECASE)
_ORDINAL_WORD = re.compile(_ORDINAL, re.IGNORECASE)
_BARE_HEADING = re.compile(
    r"(?m)^[ \t]*(?:(?P<bare_ust>\d+[a-zA-Z]?\.(?:[ \t][^\n]*)?)"
    r"|(?P<bare_pkt>\d+[a-zA-Z]?\)[^\n]*))"
)
# Top-level headings are peers. ust. and pkt. nest inside them, so an article
# span runs through its ustępy and a quote cited to the article can sit in one.
_HEADING_LEVEL = {
    "part": 10,
    "title": 20,
    "sec": 20,
    "paragraph": 20,
    "paragraphs": 20,
    "art": 20,
    "ust": 30,
    "pkt": 40,
}
_MARKER = re.compile(
    r"(?P<part>\bDel\b)"
    r"|(?P<paragraphs>§§)"
    r"|(?P<paragraph>§)"
    r"|(?P<art>\bArt\.)"
    r"|(?P<ust>\bust\.)"
    r"|(?P<pkt>\bpkt\.?)"
    r"|(?P<sec>\bsec(?:tion)?\.?)"
    r"|(?P<title>\btitle\b)",
    re.IGNORECASE,
)

_ALL_TARGETS = {
    "",
    "multiple",
    "all",
    "whole",
    "whole_bill",
    "whole bill",
    "entire",
    "entire_bill",
    "entire bill",
    "*",
}


def shield_delimiters(text: str, begin: str, end: str) -> str:
    """Break fence tokens that appear inside untrusted text.

    The replacement is not the delimiter, so a search for `end` still finds
    only the fence the program adds.
    """
    text = text.replace(end, end.replace("<", "‹", 1))
    if begin != end:
        text = text.replace(begin, begin.replace("<", "‹", 1))
    return text


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _fail(path: str) -> None:
    raise ValueError(f"Analysis JSON failed schema: {path}")


def _optional_int(value: Any, path: str) -> int | None:
    if value is None:
        return None
    if not _is_int(value):
        _fail(f"{path} must be an integer")
    return value


def _enum(value: Any, allowed: set[str], path: str) -> str:
    if not isinstance(value, str):
        _fail(f"{path} must be a string")
    normalized = value.strip().lower()
    if normalized not in allowed:
        _fail(f"{path} must be one of {', '.join(sorted(allowed))}")
    return normalized


def _copy_quote_fields(item: dict[str, Any], path: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if "quote" in item:
        if item["quote"] is not None and not isinstance(item["quote"], str):
            _fail(f"{path}.quote must be a string")
        out["quote"] = item["quote"] if isinstance(item["quote"], str) else ""
    if "quote_start" in item:
        out["quote_start"] = _optional_int(item["quote_start"], f"{path}.quote_start")
    if "quote_end" in item:
        out["quote_end"] = _optional_int(item["quote_end"], f"{path}.quote_end")
    return out


def validate_analysis(data: Any) -> dict[str, Any]:
    """Return a cleaned analysis object or raise ValueError.

    Required shape and field types are enforced. Unknown properties are
    dropped, so a model cannot smuggle extra fields downstream. A missing
    quote is allowed here and marked ungrounded later: the historical
    response shape still parses, and an absent quote is not treated as a
    finding.
    """
    if not isinstance(data, dict):
        _fail("top-level value must be an object")

    def req_str(key: str) -> str:
        if key not in data:
            _fail(f"missing {key}")
        if not isinstance(data[key], str):
            _fail(f"{key} must be a string")
        return data[key]

    title = req_str("title")
    plain_summary = req_str("plain_summary")

    if "sections" not in data or not isinstance(data["sections"], list):
        _fail("sections must be a list")
    sections: list[dict[str, Any]] = []
    for i, raw in enumerate(data["sections"]):
        if not isinstance(raw, dict):
            _fail(f"sections[{i}] must be an object")
        for key in ("section_id", "heading", "summary"):
            if key not in raw or not isinstance(raw[key], str):
                _fail(f"sections[{i}].{key} must be a string")
        section: dict[str, Any] = {
            "section_id": raw["section_id"],
            "heading": raw["heading"],
            "summary": raw["summary"],
        }
        if "significance" in raw and raw["significance"] is not None:
            section["significance"] = _enum(
                raw["significance"], SIGNIFICANCE, f"sections[{i}].significance"
            )
        if "significance_reason" in raw and raw["significance_reason"] is not None:
            if not isinstance(raw["significance_reason"], str):
                _fail(f"sections[{i}].significance_reason must be a string")
            section["significance_reason"] = raw["significance_reason"]
        section.update(_copy_quote_fields(raw, f"sections[{i}]"))
        # Unknown keys in `raw` are not copied.
        sections.append(section)

    if "beneficiaries" not in data or not isinstance(data["beneficiaries"], dict):
        _fail("beneficiaries must be an object")
    beneficiaries: dict[str, list[Any]] = {}
    for group in _BENEFICIARY_GROUPS:
        raw_items = data["beneficiaries"].get(group, [])
        if not isinstance(raw_items, list):
            _fail(f"beneficiaries.{group} must be a list")
        cleaned: list[Any] = []
        for i, item in enumerate(raw_items):
            path = f"beneficiaries.{group}[{i}]"
            if isinstance(item, str):
                cleaned.append(item)
                continue
            if not isinstance(item, dict):
                _fail(f"{path} must be a string or an object")
            if "claim" not in item or not isinstance(item["claim"], str):
                _fail(f"{path}.claim must be a string")
            claim: dict[str, Any] = {"claim": item["claim"]}
            claim.update(_copy_quote_fields(item, path))
            cleaned.append(claim)
        beneficiaries[group] = cleaned

    if "red_flags" not in data or not isinstance(data["red_flags"], list):
        _fail("red_flags must be a list")
    flags: list[dict[str, Any]] = []
    for i, raw in enumerate(data["red_flags"]):
        if not isinstance(raw, dict):
            _fail(f"red_flags[{i}] must be an object")
        for key in ("type", "section", "description", "severity"):
            if key not in raw:
                _fail(f"red_flags[{i}] missing {key}")
        flag = {
            "type": _enum(raw["type"], FLAG_TYPES, f"red_flags[{i}].type"),
            "section": raw["section"] if isinstance(raw["section"], str) else _fail(
                f"red_flags[{i}].section must be a string"
            ),
            "description": raw["description"] if isinstance(raw["description"], str) else _fail(
                f"red_flags[{i}].description must be a string"
            ),
            "severity": _enum(raw["severity"], SEVERITY, f"red_flags[{i}].severity"),
        }
        # _fail raises; the expressions above are strings when they return.
        flag.update(_copy_quote_fields(raw, f"red_flags[{i}]"))
        flags.append(flag)

    def req_str_list(key: str) -> list[str]:
        if key not in data or not isinstance(data[key], list):
            _fail(f"{key} must be a list")
        out: list[str] = []
        for i, item in enumerate(data[key]):
            if not isinstance(item, str):
                _fail(f"{key}[{i}] must be a string")
            out.append(item)
        return out

    comparable_laws = req_str_list("comparable_laws")
    open_questions = req_str_list("open_questions")

    if "metadata" not in data or not isinstance(data["metadata"], dict):
        _fail("metadata must be an object")
    metadata: dict[str, Any] = {}
    for key, value in data["metadata"].items():
        if not isinstance(key, str):
            _fail("metadata keys must be strings")
        if isinstance(value, bool) or value is None or isinstance(value, (str, int, float)):
            if key in _METADATA_ENUMS and isinstance(value, str):
                metadata[key] = _enum(value, SIGNIFICANCE, f"metadata.{key}")
            elif key in _METADATA_ENUMS and not isinstance(value, str):
                _fail(f"metadata.{key} must be a string")
            else:
                metadata[key] = value
        else:
            _fail(f"metadata.{key} must be a scalar")

    cleaned: dict[str, Any] = {
        "title": title,
        "plain_summary": plain_summary,
        "sections": sections,
        "beneficiaries": beneficiaries,
        "red_flags": flags,
        "comparable_laws": comparable_laws,
        "open_questions": open_questions,
        "metadata": metadata,
    }
    if "plain_summary_quote" in data and data["plain_summary_quote"] is not None:
        if not isinstance(data["plain_summary_quote"], str):
            _fail("plain_summary_quote must be a string")
        cleaned["plain_summary_quote"] = data["plain_summary_quote"]
    if "title_quote" in data and data["title_quote"] is not None:
        if not isinstance(data["title_quote"], str):
            _fail("title_quote must be a string")
        cleaned["title_quote"] = data["title_quote"]
    return cleaned


def locate_quote(
    quote: Any,
    source: str,
    start: Any = None,
    end: Any = None,
) -> dict[str, Any]:
    """Accept a quote only when those exact characters occur in `source`."""
    claimed_start = start if _is_int(start) else None
    claimed_end = end if _is_int(end) else None
    if not isinstance(quote, str) or not quote.strip():
        return {
            "quote": quote if isinstance(quote, str) else "",
            "quote_start": claimed_start,
            "quote_end": claimed_end,
            "grounded": False,
            "grounding_reason": "missing_quote",
        }

    candidates: list[str] = [quote]
    stripped = quote.strip()
    if stripped != quote:
        candidates.append(stripped)
    expanded: list[str] = []
    for candidate in candidates:
        expanded.append(candidate)
        if "\r\n" in candidate:
            expanded.append(candidate.replace("\r\n", "\n"))
        if "\n" in candidate:
            expanded.append(candidate.replace("\n", "\r\n"))

    seen: set[str] = set()
    for candidate in expanded:
        if candidate in seen:
            continue
        seen.add(candidate)
        if (
            claimed_start is not None
            and claimed_end is not None
            and 0 <= claimed_start <= claimed_end <= len(source)
            and source[claimed_start:claimed_end] == candidate
        ):
            return {
                "quote": candidate,
                "quote_start": claimed_start,
                "quote_end": claimed_end,
                "grounded": True,
                "grounding_reason": "exact_offset",
            }
        idx = source.find(candidate)
        if idx >= 0:
            return {
                "quote": candidate,
                "quote_start": idx,
                "quote_end": idx + len(candidate),
                "grounded": True,
                "grounding_reason": "exact",
            }

    return {
        "quote": stripped,
        "quote_start": claimed_start,
        "quote_end": claimed_end,
        "grounded": False,
        "grounding_reason": "quote_not_in_source",
    }


def _number_at(text: str, pos: int, *, roman: bool) -> str | None:
    if roman:
        match = re.match(r"\s*(\d+[a-z]?|[ivxlc]+)\b", text[pos:], re.IGNORECASE)
    else:
        match = re.match(r"\s*(\d+[a-z]?)\b", text[pos:], re.IGNORECASE)
    if not match:
        return None
    return match.group(1).lower()


def _marker_kind(name: str) -> str:
    return {
        "part": "part",
        "paragraphs": "paragraphs",
        "paragraph": "paragraph",
        "art": "art",
        "ust": "ust",
        "pkt": "pkt",
        "sec": "sec",
    }.get(name, "title")


def _paragraph_number_at(text: str, pos: int) -> tuple[str, int] | None:
    """Section number, including a spaced letter: ``34 d`` and ``1a`` are ``34d`` and ``1a``.

    ``§ 15 annet`` stays ``15``. The ``a`` of ``annet`` is not a section letter
    because another letter follows it.
    """
    match = re.match(
        r"\s*(\d+)(?:([A-Za-z])(?![A-Za-zÆØÅæøå])|\s+([A-Za-z])(?![A-Za-zÆØÅæøå]))?",
        text[pos:],
    )
    if not match:
        return None
    suffix = match.group(2) or match.group(3) or ""
    return (match.group(1) + suffix).lower(), pos + match.end()


def _append_marked(path: list[tuple[str, str]], text: str, match: re.Match[str]) -> None:
    kind = _marker_kind(match.lastgroup or "")
    if kind in ("paragraph", "paragraphs"):
        parsed = _paragraph_number_at(text, match.end())
        if parsed is None:
            if kind == "paragraphs":
                path.append((kind, ""))
            return
        number, end = parsed
        path.append((kind, number))
        if kind == "paragraph":
            ledd = _LEDD_AFTER.match(text[end:])
            if ledd:
                phrase = re.sub(r"\s+", " ", ledd.group(1)).strip().lower()
                path.append(("ledd", phrase))
        return
    number = _number_at(text, match.end(), roman=(kind in ("title", "part")))
    if number is None:
        return
    path.append((kind, number))


def section_label_key(value: str) -> tuple[tuple[str, str], ...] | None:
    """Path of `(kind, number)` pairs for a heading or a cited id.

    `Sec. 2(a)` is `(('sec', '2'),)`. `Art. 1 ust. 2` keeps both levels.
    `§ 1a` and `§ 34 d` are paragraphs `1a` and `34d`. `§ 15 annet ledd`
    keeps the ledd. `Del III` is a roman part. `§§` is a different kind,
    so it does not satisfy a citation of `§ 1`. None when no marker is present.
    """
    text = str(value)
    path: list[tuple[str, str]] = []
    for match in _MARKER.finditer(text):
        _append_marked(path, text, match)
    if not path:
        return None
    return tuple(path)


def _heading_kind(match: re.Match[str]) -> str:
    for name in (
        "us",
        "paragraph_line",
        "paragraphs",
        "paragraph",
        "amendment",
        "art",
        "ust",
        "pkt",
        "bare_ust",
        "bare_pkt",
    ):
        if match.groupdict().get(name):
            return name
    return ""


def _leading_key(heading: str) -> tuple[tuple[str, str], ...] | None:
    """The marker at the start of a heading line, ignoring later cross-references.

    `Art. 2. ... o których mowa w art. 11 ustawy` is Art. 2, not Art. 11.
    A citation such as `Art. 1 ust. 2` still uses `section_label_key`, which
    reads every marker, because that string is the path and not a sentence.
    A leading Polish quote on `„Art. 44a.` is not part of the marker.
    """
    text = _LEADING_QUOTES.sub("", heading.strip(), count=1)
    match = _MARKER.search(text)
    if match is None or text[: match.start()].strip():
        return None
    path: list[tuple[str, str]] = []
    _append_marked(path, text, match)
    if not path:
        return None
    return tuple(path)


def _own_key(kind: str, heading: str) -> tuple[tuple[str, str], ...] | None:
    if kind == "bare_ust":
        match = re.match(r"\s*(\d+[a-zA-Z]?)\.", heading)
        if not match:
            return None
        return (("ust", match.group(1).lower()),)
    if kind == "bare_pkt":
        match = re.match(r"\s*(\d+[a-zA-Z]?)\)", heading)
        if not match:
            return None
        return (("pkt", match.group(1).lower()),)
    return _leading_key(heading)


def _explicit_heading(match: re.Match[str]) -> dict[str, Any] | None:
    kind = _heading_kind(match)
    own = _own_key(kind, match.group(0))
    if not own:
        return None
    level_kind = own[0][0]
    if level_kind == "ledd":
        level_kind = "paragraph"
    heading = match.group(0).strip()
    level = _HEADING_LEVEL[level_kind]
    # „Art. 44a. is the text being inserted, nested under the amending article.
    if level_kind == "art" and _LEADING_QUOTES.match(heading):
        level = 25
    return {
        "start": match.start(),
        "heading": heading,
        "kind": kind,
        "own": own,
        "level": level,
    }


def _last_nonempty_line(text: str) -> str | None:
    for line in reversed(text.splitlines()):
        if line.strip():
            return line.strip()
    return None


def _first_nonempty_line(text: str) -> str | None:
    for line in text.splitlines():
        if line.strip():
            return line.strip()
    return None


def _is_wrapped_section_reference(source: str, match: re.Match[str]) -> bool:
    """A bare ``§ N`` continued from the previous line and into lowercase text.

    ``§ 6.`` and ``§ 1 Formål`` stay headings. ``§§ 3`` is not matched as a
    heading at all. This catches a singular marker with no period and no title
    when the sentence did not end above it and the next line carries on in
    lowercase.
    """
    if not _BARE_SINGULAR_SECTION.fullmatch(match.group(0).strip()):
        return False
    previous = _last_nonempty_line(source[: match.start()])
    if previous is None or _SENTENCE_END.search(previous):
        return False
    following = _first_nonempty_line(source[match.end() :])
    return following is not None and following[:1].islower()


def _heading_matches(source: str) -> list[re.Match[str]]:
    return [
        match
        for match in _HEADING.finditer(source)
        if not _is_wrapped_section_reference(source, match)
    ]


def _roman_token(token: str) -> str | None:
    if not token or not _ROMAN_OK.fullmatch(token):
        return None
    return token.lower()


def _is_part_line(source: str, match: re.Match[str]) -> bool:
    """A roman line is a part when it is ``Del III`` or introduces an amendment.

    ``I`` followed by ``I lov …``, and ``III`` followed by ``1. Endringene``,
    are parts. A lone ``I`` in other text is not.
    """
    if _roman_token(match.group("roman")) is None:
        return False
    if match.group(0).strip().lower().startswith("del "):
        return True
    following = _first_nonempty_line(source[match.end() :])
    return following is not None and _PART_INTRO.match(following) is not None


def _paragraph_identity(own: tuple[tuple[str, str], ...]) -> tuple:
    paragraphs = tuple(item for item in own if item[0] in ("paragraph", "paragraphs"))
    ledds = tuple(item for item in own if item[0] == "ledd")
    return paragraphs, ledds


def _drop_repeated_statute_title(explicit: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """``§ 2 skal lyde:`` followed by ``§ 2 Definisjoner`` is one section.

    The instruction line opens the span. The statute's own title restates the
    same number and is not a second heading.
    """
    kept: list[dict[str, Any]] = []
    for item in explicit:
        if kept:
            previous = kept[-1]
            same = _paragraph_identity(previous["own"]) == _paragraph_identity(item["own"])
            if (
                same
                and _paragraph_identity(item["own"])[0]
                and _SKAL_LYDE.search(previous["heading"])
                and not _SKAL_LYDE.search(item["heading"])
                and item["start"] - previous["start"] < 800
            ):
                continue
        kept.append(item)
    return kept


def _justification_offset(source: str) -> int | None:
    match = _JUSTIFICATION.search(source)
    if match is None:
        return None
    return match.start()


def bill_section_spans(source: str) -> list[dict[str, Any]]:
    """One span per heading.

    A top-level heading runs until the next top-level heading, so it contains
    the ust. and pkt. under it. A ust. runs until the next ust. or a higher
    heading. Bare `1.` / `1)` lines count only inside an `Art.` span.
    A roman part (`I`, `II`, `Del III`) contains the sections under it.
    Nothing after a line that is only `UZASADNIENIE` is a bill article.
    """
    cutoff = _justification_offset(source)
    explicit: list[dict[str, Any]] = []
    for match in _heading_matches(source):
        if cutoff is not None and match.start() >= cutoff:
            continue
        if _is_inserted_article_heading(source, match):
            continue
        item = _explicit_heading(match)
        if item is not None:
            explicit.append(item)
    for match in _PART_LINE.finditer(source):
        if cutoff is not None and match.start() >= cutoff:
            continue
        if not _is_part_line(source, match):
            continue
        roman = _roman_token(match.group("roman"))
        if roman is None:
            continue
        explicit.append(
            {
                "start": match.start(),
                "heading": match.group(0).strip(),
                "kind": "part",
                "own": (("part", roman),),
                "level": _HEADING_LEVEL["part"],
            }
        )
    explicit.sort(key=lambda item: item["start"])
    explicit = _drop_repeated_statute_title(explicit)

    art_ranges: list[tuple[int, int]] = []
    for index, item in enumerate(explicit):
        if item["kind"] != "art":
            continue
        end = cutoff if cutoff is not None else len(source)
        for nxt in explicit[index + 1 :]:
            if nxt["level"] <= item["level"]:
                end = nxt["start"]
                break
        if cutoff is not None:
            end = min(end, cutoff)
        if end > item["start"]:
            art_ranges.append((item["start"], end))

    explicit_starts = {item["start"] for item in explicit}
    bare: list[dict[str, Any]] = []
    for match in _BARE_HEADING.finditer(source):
        if match.start() in explicit_starts:
            continue
        if not any(lo <= match.start() < hi for lo, hi in art_ranges):
            continue
        item = _explicit_heading(match)
        if item is not None:
            bare.append(item)

    raw = sorted(explicit + bare, key=lambda item: item["start"])
    stack: list[tuple[int, tuple[tuple[str, str], ...]]] = []
    spans: list[dict[str, Any]] = []
    for item in raw:
        level = item["level"]
        while stack and stack[-1][0] >= level:
            stack.pop()
        parent: tuple[tuple[str, str], ...] = stack[-1][1] if stack else ()
        full = parent + item["own"]
        stack.append((level, full))
        spans.append(
            {
                "start": item["start"],
                "end": len(source),
                "heading": item["heading"],
                "key": full,
                "level": level,
            }
        )
    for index, span in enumerate(spans):
        for nxt in spans[index + 1 :]:
            if nxt["level"] <= span["level"]:
                span["end"] = nxt["start"]
                break
        if cutoff is not None and span["start"] < cutoff < span["end"]:
            span["end"] = cutoff
    _mark_toc_runs(source, spans)
    return spans


def _heading_line_end(source: str, start: int, end: int) -> int:
    line_end = source.find("\n", start, end)
    if line_end < 0:
        return end
    return line_end


def _mark_toc_runs(source: str, spans: list[dict[str, Any]]) -> None:
    """Flag headings that sit in a dense contents list near the top of the bill.

    A contents line repeats a later heading and has no prose of its own, so
    two matches for "Sec. 101" are not two sections. The body occurrence is
    the one outside the run, or, when the body heading itself is short enough
    to fall inside the run, the one with real prose under it.
    """
    for span in spans:
        line_end = _heading_line_end(source, span["start"], span["end"])
        span["body_chars"] = len(source[line_end:span["end"]].strip())
        span["in_toc"] = False
    if len(spans) < _TOC_MIN_RUN:
        return
    window = max(_TOC_TOP_WINDOW, len(source) // 5)
    thin: list[bool] = []
    for index, span in enumerate(spans):
        next_start = spans[index + 1]["start"] if index + 1 < len(spans) else len(source)
        gap = source[_heading_line_end(source, span["start"], span["end"]):next_start]
        thin.append(len(gap.strip()) <= _TOC_MAX_GAP)
    index = 0
    while index < len(spans):
        if not thin[index]:
            index += 1
            continue
        end = index + 1
        while end < len(spans) and thin[end]:
            end += 1
        if end - index >= _TOC_MIN_RUN and spans[index]["start"] <= window:
            for cursor in range(index, end):
                spans[cursor]["in_toc"] = True
        index = end


def _toc_body_choice(matches: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The contents-list span that actually has prose, when the others do not."""
    best = max(matches, key=lambda span: span.get("body_chars") or 0)
    best_chars = best.get("body_chars") or 0
    second = 0
    for span in matches:
        if span is best:
            continue
        second = max(second, span.get("body_chars") or 0)
    if best_chars < _TOC_BODY_MIN or best_chars < second + _TOC_BODY_MIN:
        return None
    return best


def _keys_match(
    heading_key: tuple[tuple[str, str], ...] | None,
    cited_key: tuple[tuple[str, str], ...],
) -> bool:
    if not heading_key:
        return False
    if heading_key == cited_key:
        return True
    # "ust. 2" matches the ust. 2 inside whichever article, and two of them
    # are ambiguous. An empty §§ number must not match §§ 4.
    if len(cited_key) < len(heading_key) and heading_key[-len(cited_key) :] == cited_key:
        return all(number for _kind, number in cited_key)
    return _ledd_subset_match(heading_key, cited_key)


def _ledd_ordinals(phrase: str) -> set[str]:
    return {match.group(0).lower() for match in _ORDINAL_WORD.finditer(phrase)}


def _ledd_subset_match(
    heading_key: tuple[tuple[str, str], ...],
    cited_key: tuple[tuple[str, str], ...],
) -> bool:
    """``§ 44 annet ledd`` matches ``§ 44 første og annet ledd skal lyde:``.

    The paragraph numbers have to be the same, every cited ordinal has to be
    one of the heading's ordinals, and ``nytt`` has to agree. A bare ``§ 44``
    does not match a ledd heading here. When the bill has no plain ``§ 44``
    span, `accept_quote` searches the union of that paragraph's ledd spans
    instead. A part wrapped around the heading does not get in the way.
    """

    def split(key: tuple[tuple[str, str], ...]) -> tuple[list, list, list, list]:
        paragraphs = [item for item in key if item[0] in ("paragraph", "paragraphs")]
        ledds = [item for item in key if item[0] == "ledd"]
        parts = [item for item in key if item[0] == "part"]
        other = [item for item in key if item[0] not in ("paragraph", "paragraphs", "ledd", "part")]
        return paragraphs, ledds, parts, other

    heading_paragraphs, heading_ledds, heading_parts, heading_other = split(heading_key)
    cited_paragraphs, cited_ledds, cited_parts, cited_other = split(cited_key)
    if not cited_ledds or not heading_ledds or heading_paragraphs != cited_paragraphs:
        return False
    if heading_other or cited_other:
        return False
    if cited_parts and cited_parts != heading_parts:
        return False
    heading_ords: set[str] = set()
    heading_nytt = False
    for _kind, phrase in heading_ledds:
        heading_ords |= _ledd_ordinals(phrase)
        if phrase.startswith("nytt "):
            heading_nytt = True
    cited_ords: set[str] = set()
    cited_nytt = False
    for _kind, phrase in cited_ledds:
        cited_ords |= _ledd_ordinals(phrase)
        if phrase.startswith("nytt "):
            cited_nytt = True
    if not cited_ords or not cited_ords <= heading_ords:
        return False
    return heading_nytt == cited_nytt


def _is_inserted_article_heading(source: str, match: re.Match[str]) -> bool:
    """An ``Art.`` line that is the text inserted by ``w brzmieniu:``.

    ``1) po art. 44 dodaje się art. 44a w brzmieniu:`` followed by
    ``„Art. 44a.`` is the body of pkt 1, not a new article. The pkt stays
    under the amending article. A later ``Art. 2`` does not follow that
    phrase and stays a heading.
    """
    if _heading_kind(match) != "art":
        return False
    return _INSERTION_LEAD.search(source[: match.start()].rstrip()) is not None


# How specific a marker is. A bracketed marker is combined only when it is
# more specific than the cite outside the brackets. ``Del I (§ 44)`` becomes
# ``Del I § 44``. ``Art. 1 pkt 1 (nowy art. 44a)`` stays pkt 1: the bracket
# names the article inserted in that point, and it is not a wider article.
_CITE_DEPTH = {
    "part": 10,
    "title": 20,
    "sec": 20,
    "paragraph": 20,
    "paragraphs": 20,
    "art": 20,
    "ust": 30,
    "ledd": 35,
    "pkt": 40,
}


def _cite_depth(key: tuple[tuple[str, str], ...]) -> int:
    return max(_CITE_DEPTH[kind] for kind, _number in key)


def _citation_text(cited: str) -> str:
    """Combine a bracketed section with the outer cite. Drop a bare note.

    ``Del I (§ 44)`` becomes ``Del I § 44``, so a quote has to sit in § 44
    inside Del I. ``Art. 1 pkt 1 (nowy art. 44a)`` stays ``Art. 1 pkt 1``:
    the bracket names the article inserted in that point, not a cite of
    all of Art. 1. A bracket with no section marker is a note and is
    dropped when the rest of the cite still has a marker. ``Sec. 2(a)``
    has no marker inside the parentheses. A cite that is only the
    parenthetical is left as written.
    """
    if _CITATION_PAREN.search(cited) is None:
        return cited
    parts: list[str] = []
    cursor = 0
    for match in _CITATION_PAREN.finditer(cited):
        parts.append(cited[cursor:match.start()])
        inner = match.group(0).strip()
        if inner.startswith("(") and inner.endswith(")"):
            inner = inner[1:-1].strip()
        inner_key = section_label_key(inner) if inner else None
        outside = cited[: match.start()] + " " + cited[match.end() :]
        outer_key = section_label_key(outside)
        if inner_key and outer_key and _cite_depth(inner_key) > _cite_depth(outer_key):
            parts.append(" " + inner + " ")
        else:
            parts.append(" ")
        cursor = match.end()
    parts.append(cited[cursor:])
    combined = re.sub(r"\s+", " ", "".join(parts)).strip()
    if combined and combined != cited.strip() and section_label_key(combined):
        return combined
    return cited


def _merge_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Join ranges that touch or overlap. A gap between them stays a gap."""
    if not ranges:
        return []
    ordered = sorted(ranges)
    merged: list[tuple[int, int]] = [ordered[0]]
    for start, end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _bare_paragraph_cite(cited: str) -> tuple[str, tuple[tuple[str, str], ...]] | None:
    """``§ 15`` and ``Del I § 15``. None when a ledd or another marker is named.

    ``§§`` is a different kind. ``§ 15 annet ledd`` is not bare.
    """
    key = section_label_key(cited)
    if not key:
        return None
    paragraphs = [item for item in key if item[0] == "paragraph"]
    ledds = [item for item in key if item[0] == "ledd"]
    others = [item for item in key if item[0] not in ("paragraph", "ledd", "part")]
    parts = tuple(item for item in key if item[0] == "part")
    if len(paragraphs) != 1 or not paragraphs[0][1] or ledds or others:
        return None
    return paragraphs[0][1], parts


def _span_law_scope(key: tuple[tuple[str, str], ...]) -> tuple[tuple[str, str], ...]:
    """The path above the paragraph. A roman part is the amending act.

    The extractor stores that part on the span. It does not store the act's
    name. Innst. 29 L puts the 1973 act in part I and the 2017 act in part II.
    Two parts are two laws. A span with no part has an empty scope.
    """
    for index, (kind, _number) in enumerate(key):
        if kind in ("paragraph", "paragraphs"):
            return tuple(key[:index])
    return tuple(key)


def _bare_paragraph_ledd_union(
    cited: str, spans: list[dict[str, Any]]
) -> tuple[str, list[tuple[int, int]]] | None:
    """Search ranges for a bare ``§ N`` when every heading for N is a ledd.

    None when the citation is not a bare paragraph, so the caller keeps the
    ordinary result. A plain ``§ N`` span is handled by `resolve_cited_span`
    and this function is not asked. ``§ 15`` does not take ``§ 150`` or
    ``§ 15a``. Ledd spans under two parts are not one paragraph: the
    citation is ambiguous, because the part is the only law boundary the
    extractor records. A quote from another paragraph is not in the union.
    """
    parsed = _bare_paragraph_cite(cited)
    if parsed is None:
        return None
    number, cited_parts = parsed
    matched: list[dict[str, Any]] = []
    for span in spans:
        key = span.get("key") or ()
        paragraphs = [item for item in key if item[0] == "paragraph"]
        ledds = [item for item in key if item[0] == "ledd"]
        others = [item for item in key if item[0] not in ("paragraph", "ledd", "part")]
        if len(paragraphs) != 1 or paragraphs[0][1] != number or not ledds or others:
            continue
        scope = _span_law_scope(key)
        if cited_parts and scope != cited_parts:
            continue
        matched.append(span)
    # A contents line that repeats a body heading is not a second paragraph.
    # When every match was flagged as contents, those lines are the body.
    body = [span for span in matched if not span.get("in_toc")]
    chosen = body or matched
    grouped: dict[tuple[tuple[str, str], ...], list[dict[str, Any]]] = {}
    for span in chosen:
        grouped.setdefault(_span_law_scope(span.get("key") or ()), []).append(span)
    if not grouped:
        return "section_unmatched", []
    if len(grouped) != 1:
        return "section_ambiguous", []
    ranges = _merge_ranges([(span["start"], span["end"]) for span in next(iter(grouped.values()))])
    if not ranges:
        return "section_unmatched", []
    return "ok", ranges


def _single_article_number(cited: str) -> str | None:
    """``art. 44a`` and nothing else. ``Art. 1 pkt 1`` is not this."""
    key = section_label_key(cited)
    if not key or len(key) != 1 or key[0][0] != "art" or not key[0][1]:
        return None
    return key[0][1]


def _inserted_article_range(
    cited: str, source: str, spans: list[dict[str, Any]]
) -> tuple[str, tuple[int, int] | None] | None:
    """The pkt that inserts ``art. 44a``, when no heading is that article.

    None when the citation is not a single article id. The number has to be
    the inserted article, not a prefix: ``art. 44`` does not match ``art. 44a``.
    The innermost span that contains the insertion is used, so the quote has
    to sit in that pkt and not in a later point of the same amending article.
    Two insertions of the same number are ambiguous.
    """
    number = _single_article_number(cited)
    if number is None:
        return None
    found: list[tuple[int, int]] = []
    seen: set[tuple[int, int]] = set()
    for match in _INSERTED_ART.finditer(source):
        if match.group(1).lower() != number:
            continue
        index = match.start()
        containing = [span for span in spans if span["start"] <= index < span["end"]]
        body = [span for span in containing if not span.get("in_toc")]
        pool = body or containing
        if not pool:
            continue
        inner = min(pool, key=lambda span: (span["end"] - span["start"], span["start"]))
        region = (inner["start"], inner["end"])
        if region not in seen:
            seen.add(region)
            found.append(region)
    if not found:
        return "section_unmatched", None
    if len(found) != 1:
        return "section_ambiguous", None
    return "ok", found[0]


_BARE_ROMAN_CITE = re.compile(
    r"^\s*[IVXLC]+(?:\s*(?:og|and|,|–|-)\s*[IVXLC]+)*\s*$",
    re.IGNORECASE,
)
_ROMAN_WORD = re.compile(r"[IVXLC]+", re.IGNORECASE)
_LEADING_ROMAN = re.compile(
    r"^\s*(?P<roman>[IVXLC]+)\b(?P<rest>.*)$",
    re.IGNORECASE | re.DOTALL,
)
_FOLLOWING_ROMAN = re.compile(
    r"^\s*(?:og|and|,|–|-)\s*[IVXLC]+\b",
    re.IGNORECASE,
)


def _bill_has_roman_parts(spans: list[dict[str, Any]]) -> bool:
    """True when a heading is a roman part, such as ``Del II`` or a bare ``II``."""
    for span in spans:
        key = span.get("key") or ()
        if len(key) == 1 and key[0][0] == "part" and _roman_token(str(key[0][1]).upper()):
            return True
    return False


def _bare_roman_part_ranges(
    cited: str, spans: list[dict[str, Any]]
) -> tuple[str, list[tuple[int, int]], bool] | None:
    """``II``, ``III``, and ``II og III`` when this bill numbers parts that way.

    None when the citation is not only roman numerals, or when the bill has
    no roman part headings. The caller then keeps the ordinary result, so a
    bill without those parts does not treat ``II`` as a section. Each numeral
    has to match one part. Two parts are the union of those spans. ``Del II
    og III`` is not this form: it already names Del II.
    """
    if _BARE_ROMAN_CITE.fullmatch(cited.strip()) is None:
        return None
    if not _bill_has_roman_parts(spans):
        return None
    ranges: list[tuple[int, int]] = []
    for token in _ROMAN_WORD.findall(cited):
        if _roman_token(token) is None:
            return "section_unmatched", [], False
        status, span = resolve_cited_span(f"Del {token}", spans)
        if status != "ok" or span is None:
            return status, [], False
        ranges.append(span)
    if not ranges:
        return "section_unmatched", [], False
    return "ok", ranges, False


def _prefix_bare_part(cited: str, spans: list[dict[str, Any]]) -> str:
    """``II (§ 37 a oppheves)`` becomes ``Del II (§ 37 a oppheves)``.

    The part has to be one heading in this bill. A note in parentheses is
    kept for the bracket rule, which drops it. A second roman (``II og III``)
    is left alone. A bill without roman parts is left alone.
    """
    if not _bill_has_roman_parts(spans):
        return cited
    match = _LEADING_ROMAN.match(cited)
    if match is None or _roman_token(match.group("roman")) is None:
        return cited
    rest = match.group("rest")
    if not rest.strip() or _FOLLOWING_ROMAN.match(rest):
        return cited
    note_only = "(" in rest and not _CITATION_PAREN.sub("", rest).strip()
    if section_label_key(rest) is None and section_label_key(cited) is None and not note_only:
        return cited
    status, _span = resolve_cited_span(f"Del {match.group('roman')}", spans)
    if status != "ok":
        return cited
    return f"Del {match.group('roman')}{rest}"


def _resolve_cited_ranges(
    cited: str, source: str, spans: list[dict[str, Any]]
) -> tuple[str, list[tuple[int, int]], bool]:
    """Ranges a quote may occupy, and whether the part span may be tried.

    The third value is true only for one ordinary heading match. A ledd
    union and an inserted article are not widened to the roman part, which
    contains other paragraphs. A bare roman (``II``, ``III``, ``II og III``)
    is a part citation when the bill has those parts and each numeral matches
    one of them. ``II (§ 37 a)`` names that part, so the part-widening rule
    can keep the enacting line that sits above the paragraph.
    """
    bare = _bare_roman_part_ranges(cited, spans)
    if bare is not None:
        return bare
    cited = _citation_text(_prefix_bare_part(cited, spans))
    status, span = resolve_cited_span(cited, spans)
    if status == "ok" and span is not None:
        return "ok", [span], True
    if status == "section_ambiguous":
        return "section_ambiguous", [], False
    bare = _bare_paragraph_ledd_union(cited, spans)
    if bare is not None:
        bare_status, ranges = bare
        if bare_status == "ok" and ranges:
            return "ok", ranges, False
        return bare_status, [], False
    inserted = _inserted_article_range(cited, source, spans)
    if inserted is not None:
        inserted_status, region = inserted
        if inserted_status == "ok" and region is not None:
            return "ok", [region], False
        return inserted_status, [], False
    return status, [], False


def resolve_cited_span(
    cited: str, spans: list[dict[str, Any]]
) -> tuple[str, tuple[int, int] | None]:
    """Map a cited section id onto exactly one heading span.

    Blank, "multiple", or any other whole-bill target is ambiguous. An id
    that matches no heading is unmatched. Two body headings with the same
    number are ambiguous. A table-of-contents line that repeats a body
    heading is not a second section: the body occurrence is used. All of
    the refused cases are refused rather than searched at large. A quote
    cited to Art. 1 may sit in an ust. of that article. A quote cited to
    ust. 2 has to sit in that ustęp.
    """
    if flag_targets_all(cited):
        return "section_ambiguous", None
    key = section_label_key(cited)
    if key is None:
        return "section_unmatched", None
    matches = [span for span in spans if _keys_match(span.get("key"), key)]
    if len(matches) == 1:
        return "ok", (matches[0]["start"], matches[0]["end"])
    if not matches:
        return "section_unmatched", None
    body = [span for span in matches if not span.get("in_toc")]
    if len(body) == 1:
        return "ok", (body[0]["start"], body[0]["end"])
    if len(body) > 1:
        return "section_ambiguous", None
    chosen = _toc_body_choice(matches)
    if chosen is not None:
        return "ok", (chosen["start"], chosen["end"])
    return "section_ambiguous", None


def _contained(start: int, end: int, ranges: list[tuple[int, int]]) -> bool:
    return any(lo <= start and end <= hi for lo, hi in ranges)


def _overlaps(start: int, end: int, span: tuple[int, int]) -> bool:
    return start < span[1] and end > span[0]


def _hits(source: str, candidate: str) -> list[tuple[int, int]]:
    found = []
    cursor = 0
    while True:
        index = source.find(candidate, cursor)
        if index < 0:
            return found
        found.append((index, index + len(candidate)))
        cursor = index + 1


def _is_match_space(char: str) -> bool:
    """Whitespace that collapses for matching. A zero-width space does not."""
    if char in "\t\n\r\v\f\u2028\u2029":
        return True
    return unicodedata.category(char) == "Zs"


def _is_lower_letter(char: str) -> bool:
    return bool(char) and char.islower() and unicodedata.category(char).startswith("L")


def _is_letter(char: str) -> bool:
    return bool(char) and unicodedata.category(char).startswith("L")


def _collapse_match_units(
    units: list[tuple[str, int, str]],
) -> tuple[str, list[int]]:
    """Collapse whitespace, drop soft hyphens, and join a safe line-break hyphen.

    `units` are `(folded char, original end, original slice)`. The slice is
    empty for the tail of a ligature expansion. A joined hyphen keeps the
    original characters inside the mapped span: the letters on either side
    still point at their own offsets, so the slice from the first letter
    through the last includes the hyphen and the newline.
    """
    out_chars: list[str] = []
    ends = [0]
    index = 0
    count = len(units)
    while index < count:
        char, end, orig = units[index]
        if char == "\u00ad" or orig == "\u00ad":
            index += 1
            continue
        if _line_hyphen_break(units, index, out_chars):
            index += 1
            while index < count and _unit_is_space(units[index]):
                index += 1
            continue
        if _ascii_quote_digraph(units, index):
            # Govinfo prints quotation marks as `` and '', and some extracts
            # use ‘‘ and ’’. Both sides fold to one straight double quote,
            # and the span still covers both original characters.
            out_chars.append('"')
            ends.append(units[index + 1][1])
            index += 2
            continue
        if _unit_is_space((char, end, orig)):
            nxt = index
            while nxt < count and _unit_is_space(units[nxt]):
                nxt += 1
            # A PDF often leaves a space before a comma or a period
            # ("niewielki , pozytywny", "Art. 44a ."). The quote does not.
            # Drop that space. A space after the mark stays.
            if nxt < count and units[nxt][0] in ",.;:":
                index = nxt
                continue
            out_chars.append(" ")
            ends.append(units[nxt - 1][1])
            index = nxt
            continue
        out_chars.append(char)
        ends.append(end)
        index += 1
    return "".join(out_chars), ends


def _unit_is_space(unit: tuple[str, int, str]) -> bool:
    char, _end, orig = unit
    if _is_match_space(char):
        return True
    return bool(orig) and all(_is_match_space(piece) for piece in orig)


def _unit_has_break(unit: tuple[str, int, str]) -> bool:
    char, _end, orig = unit
    return any(piece in "\n\r\u2028\u2029" for piece in (char, orig))


# Characters that fold to one apostrophe and, as a pair, are a double quote.
# GovInfo prints `` and '' . Some extracts use ‘‘ and ’’ (two single curls).
_QUOTE_APOSTROPHE = frozenset({"'", "\u2018", "\u2019", "\u201a", "\u201b"})


def _ascii_quote_digraph(units: list[tuple[str, int, str]], index: int) -> bool:
    """True when two adjacent quotes are one double quote.

    GovInfo's `` and '' pair, and the same pair written with curly singles
    (‘‘ and ’’), fold to one straight double quote. The two characters have
    to be adjacent. A single apostrophe, including in a contraction, stays.
    """
    if index + 1 >= len(units):
        return False
    char, end, orig = units[index]
    next_char, next_end, next_orig = units[index + 1]
    if not orig or not next_orig:
        return False
    if char == "`" and next_char == "`":
        return orig == "`" and next_orig == "`" and next_end == end + 1
    if char != "'" or next_char != "'":
        return False
    if orig not in _QUOTE_APOSTROPHE or next_orig not in _QUOTE_APOSTROPHE:
        return False
    return next_end == end + len(next_orig)


def _line_hyphen_break(
    units: list[tuple[str, int, str]],
    index: int,
    out_chars: list[str],
) -> bool:
    """Join `word-\\nword` only for a lowercase syllable split.

    The hyphen must be an ASCII hyphen-minus at the end of the line, not an
    en dash or em dash that the match fold turned into "-". A space before
    the line break is not a split. The left piece is at least four lowercase
    letters and is not the tail of a capitalized word. The right piece is two
    to four lowercase letters. That covers a PDF split such as
    "regional-\\nnego" and refuses "cat-\\ndog", "state-\\nowned",
    "pre-\\nexisting", and "Well-\\nknown".
    """
    char, _end, orig = units[index]
    if char != "-" or orig != "-":
        return False
    run = 0
    cursor = len(out_chars) - 1
    while cursor >= 0 and _is_lower_letter(out_chars[cursor]):
        run += 1
        cursor -= 1
    if run < 4:
        return False
    if cursor >= 0 and _is_letter(out_chars[cursor]):
        return False
    nxt = index + 1
    if nxt >= len(units) or not _unit_is_space(units[nxt]):
        return False
    # The hyphen has to end the line. A space before the break is "word- word",
    # which is not a PDF syllable split. Indentation after the break is allowed.
    saw_break = False
    while nxt < len(units) and _unit_is_space(units[nxt]):
        if _unit_has_break(units[nxt]):
            saw_break = True
        elif not saw_break:
            return False
        nxt += 1
    if not saw_break or nxt >= len(units):
        return False
    right = 0
    while nxt < len(units) and _is_lower_letter(units[nxt][0]):
        right += 1
        nxt += 1
    return 2 <= right <= 4


def _fold_char(char: str) -> str:
    """NFKC, then the quote and dash fold. œ and Œ are not expanded."""
    if char in _NFKC_KEEP:
        compat = char
    else:
        compat = unicodedata.normalize("NFKC", char)
    return "".join(_MATCH_FOLD.get(piece, piece) for piece in compat)


def fold_for_match(text: str) -> tuple[str, list[int]]:
    """NFKC, the small match fold, then whitespace collapse.

    `ends[i]` is the original end of `folded[:i]`. A match on the folded
    string at `[start, end)` covers `text[ends[start]:ends[end]]`. Ligatures
    expand to their letters and still map back onto the one original character.
    œ and Œ are not compatibility-folded. Curly quotes, Govinfo `` and '', and
    doubled single quotes (‘‘ and ’’), become one straight double quote.
    En dashes, em dashes, figure dashes, non-breaking hyphens, and the
    Unicode minus become straight quotes or "-". Runs of spaces, tabs,
    newlines, and other Unicode spaces (category Zs, including NBSP) become
    one space. A space immediately before `,` `.` `;` or `:` is dropped, so
    a PDF gap such as "niewielki , pozytywny" matches "niewielki, pozytywny".
    Soft hyphens are dropped. A line-break hyphen is joined only
    by `_line_hyphen_break`. A zero-width space is left in place.
    """
    if not text:
        return "", [0]

    nfd_chars: list[str] = []
    nfd_span: list[tuple[int, int]] = []
    origin = 0
    for char in text:
        start = origin
        origin += 1
        for piece in unicodedata.normalize("NFD", char):
            nfd_chars.append(piece)
            nfd_span.append((start, origin))

    units: list[tuple[str, int, str]] = []
    index = 0
    count = len(nfd_chars)
    while index < count:
        nxt = index + 1
        while nxt < count and unicodedata.combining(nfd_chars[nxt]):
            nxt += 1
        cluster = "".join(nfd_chars[index:nxt])
        composed = unicodedata.normalize("NFC", cluster)
        if composed == cluster:
            pieces = [(nfd_chars[pos], nfd_span[pos]) for pos in range(index, nxt)]
        else:
            span = (nfd_span[index][0], nfd_span[nxt - 1][1])
            pieces = [(char, span) for char in composed]
        for char, (start, end) in pieces:
            original = text[start:end]
            expanded = _fold_char(char)
            if not expanded:
                continue
            if len(expanded) == 1:
                units.append((expanded, end, original))
            else:
                # The first expanded letter carries the original character.
                # The rest map to an empty slice so the end offset stays put.
                for offset, folded_char in enumerate(expanded):
                    units.append((folded_char, end, original if offset == 0 else ""))
        index = nxt
    return _collapse_match_units(units)


# A Sejm journal citation and nothing else. "(Dz. U." then an optional
# "z YYYY r.", then optional poz. and/or nr number lists joined by ",",
# " i ", or " oraz ", then an optional ", z późn. zm.", then ")".
# "nie", amounts, art./ust./pkt, and any other word fail the pattern, so they
# are not skipped. Dz. Urz., M.P., and "(t.j. Dz. U. ...)" are not this form.
_NUM_LIST = r"\d+(?:\s*(?:,\s*|\s+i\s+|\s+oraz\s+)\d+)*"
_POZ_LIST = rf"poz\.\s*{_NUM_LIST}"
_NR_LIST = rf"nr\s+{_NUM_LIST}"
_CITATION_LISTS = (
    rf"(?:{_POZ_LIST}(?:\s*(?:,\s*|\s+i\s+|\s+oraz\s+){_NR_LIST})?"
    rf"|{_NR_LIST}(?:\s*(?:,\s*|\s+i\s+|\s+oraz\s+){_POZ_LIST})?)"
)
_JOURNAL_PAREN = re.compile(
    r"\(\s*[Dd]z\.\s*[Uu]\.\s*"
    r"(?:z\s+\d{4}\s+r\.\s+)?"
    rf"(?:{_CITATION_LISTS}\s*)?"
    r"(?:,\s*z\s+późn\.\s*zm\.\s*)?"
    r"\)"
)


def _find_folded(folded: str, ends: list[int], needle: str) -> list[tuple[int, int]]:
    found = []
    cursor = 0
    needle_len = len(needle)
    while True:
        index = folded.find(needle, cursor)
        if index < 0:
            return found
        found.append((ends[index], ends[index + needle_len]))
        cursor = index + 1


def _omit_folded_span(folded: str, ends: list[int], start: int, end: int) -> tuple[str, list[int]]:
    """Drop one folded span and collapse the space it leaves. Ends stay original offsets."""
    kept: list[str] = []
    kept_ends = [ends[0]]
    for index, char in enumerate(folded):
        if start <= index < end:
            continue
        kept.append(char)
        kept_ends.append(ends[index + 1])
    out: list[str] = []
    out_ends = [kept_ends[0]]
    for pos, char in enumerate(kept):
        if char == " " and out and out[-1] == " ":
            out_ends[-1] = kept_ends[pos + 1]
            continue
        out.append(char)
        out_ends.append(kept_ends[pos + 1])
    return "".join(out), out_ends


# A single letter list marker after whitespace has been collapsed: "a. ".
# One such marker may be absent from a quote. Two markers are not removed
# in the same attempt, and a quote that still contains a marker is not rewritten.
_LIST_MARKER = re.compile(r"(?<!\S)[a-zæøå]\. ")


def _folded_hits(source: str, candidate: str, ends: list[int], folded_source: str) -> list[tuple[int, int]]:
    """Matches of `candidate` in `source`, as offsets into the original source.

    A quote that does not itself contain a journal citation may cross one
    citation-only `(Dz. U. ...)` parenthetical. A second citation is not
    removed in the same attempt, so two gaps cannot be bridged. A quote may
    also drop one letter list marker (`a.`) that sits in the bill. Dropping
    a second marker, or any other word, does not match.
    """
    folded_quote, _quote_ends = fold_for_match(candidate)
    if not folded_quote:
        return []
    found = _find_folded(folded_source, ends, folded_quote)
    if found or _JOURNAL_PAREN.search(folded_quote):
        return found
    hits: list[tuple[int, int]] = []
    seen: set[tuple[int, int]] = set()
    for match in _JOURNAL_PAREN.finditer(folded_source):
        stripped, stripped_ends = _omit_folded_span(
            folded_source, ends, match.start(), match.end()
        )
        for hit in _find_folded(stripped, stripped_ends, folded_quote):
            if hit not in seen:
                seen.add(hit)
                hits.append(hit)
    if hits or _LIST_MARKER.search(folded_quote):
        return hits
    for match in _LIST_MARKER.finditer(folded_source):
        stripped, stripped_ends = _omit_folded_span(
            folded_source, ends, match.start(), match.end()
        )
        for hit in _find_folded(stripped, stripped_ends, folded_quote):
            if hit not in seen:
                seen.add(hit)
                hits.append(hit)
    return hits


def _ellipsis_fragments(folded_quote: str) -> list[str] | None:
    """Pieces of a quote split on `...`. None when that split is not usable.

    A leading or trailing ellipsis leaves one fragment, which still has to
    satisfy the quote length floor. An internal ellipsis leaves two or more,
    and each one has to be long enough that single words cannot chain.
    """
    if not _ELLIPSIS.search(folded_quote):
        return None
    parts = [part.strip() for part in _ELLIPSIS.split(folded_quote)]
    parts = [part for part in parts if part]
    if not parts:
        return None
    if len(parts) >= 2:
        for part in parts:
            length, alnum = _length_counts(part)
            if length < MIN_ELLIPSIS_FRAGMENT_CHARS or alnum < MIN_ELLIPSIS_FRAGMENT_ALNUM:
                return None
    return parts


def _consume_ellipsis(folded: str, pos: int, fragments: list[str]) -> int | None:
    for fragment in fragments:
        next_at = folded.find(fragment, pos)
        if next_at < 0 or next_at - pos > MAX_ELLIPSIS_GAP:
            return None
        pos = next_at + len(fragment)
    return pos


def _ellipsis_hits(
    folded_source: str,
    ends: list[int],
    candidate: str,
) -> list[tuple[int, int]]:
    """In-order fragment matches for a quote that uses an ellipsis as a gap.

    The span runs from the start of the first fragment to the end of the
    last, so a gap that crosses a section boundary is not contained in
    either section. Offsets are into the original source.
    """
    folded_quote, _quote_ends = fold_for_match(candidate)
    fragments = _ellipsis_fragments(folded_quote)
    if not fragments:
        return []
    found: list[tuple[int, int]] = []
    first = fragments[0]
    cursor = 0
    while True:
        start = folded_source.find(first, cursor)
        if start < 0:
            return found
        end = _consume_ellipsis(folded_source, start + len(first), fragments[1:])
        if end is not None:
            found.append((ends[start], ends[end]))
        cursor = start + 1


def _intersect(span: tuple[int, int], ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    start, end = span
    out = []
    for lo, hi in ranges:
        left, right = max(start, lo), min(end, hi)
        if left < right:
            out.append((left, right))
    return out


def _is_variation_selector(char: str) -> bool:
    code = ord(char)
    return 0xFE00 <= code <= 0xFE0F or 0xE0100 <= code <= 0xE01EF


def _name_tail_is_filler(name: str) -> bool:
    """True when the last word of a Unicode name matches *FILLER.

    "GAP FILLER" matches. The numbered gap fillers match too: "FILLER-1"
    and "FILLER-2" do not end in FILLER, but they are the same characters.
    """
    tail = name.rsplit(" ", 1)[-1]
    if tail == "FILLER":
        return True
    prefix = "FILLER-"
    return tail.startswith(prefix) and tail[len(prefix) :].isdigit()


def _is_punctuation_filler(char: str) -> bool:
    """Punctuation that fills a gap rather than contributing text.

    Letters named FILLER are already on the blank list. This is the same
    name rule for category P: DEVANAGARI GAP FILLER, KAWI PUNCTUATION SPACE
    FILLER, BHAIKSUKI GAP FILLER-1, and the rest.
    """
    if unicodedata.category(char)[:1] != "P":
        return False
    name = unicodedata.name(char, "")
    return bool(name) and _name_tail_is_filler(name)


def _counts_toward_quote(char: str) -> bool:
    """Allowlist: letter, number, punctuation, or symbol, and not a filler."""
    if char in _BLANK_FILLERS or _is_variation_selector(char):
        return False
    if unicodedata.category(char)[0] not in "LNPS":
        return False
    return not _is_punctuation_filler(char)


def visible_text(value: str) -> str:
    """Characters that count toward the quote length floor.

    NFKC runs first. Only letters, numbers, punctuation, and symbols remain.
    Combining marks, format characters, and whitespace drop out because they
    are outside that allowlist. Blank fillers, variation selectors, and
    punctuation whose names match *FILLER drop even when their category
    would otherwise count. A run of the same punctuation or symbol character
    counts once, so dots or underscores cannot pad a short word.
    """
    normalized = unicodedata.normalize("NFKC", value)
    kept: list[str] = []
    for char in normalized:
        if not _counts_toward_quote(char):
            continue
        category = unicodedata.category(char)
        if category[0] in "PS" and kept and kept[-1] == char:
            continue
        kept.append(char)
    return "".join(kept)


def _length_counts(value: str) -> tuple[int, int]:
    text = visible_text(value)
    alnum = sum(1 for char in text if unicodedata.category(char)[0] in "LN")
    return len(text), alnum


def quote_meets_minimum(value: str) -> bool:
    """True when the quote has enough counted characters and enough letters or digits."""
    length, alnum = _length_counts(value)
    return length >= MIN_QUOTE_CHARS and alnum >= MIN_QUOTE_ALNUM


_SENTENCE_STOP = frozenset(".!?;")


def _span_ranges(
    section_span: tuple[int, int] | list[tuple[int, int]] | None,
) -> list[tuple[int, int]]:
    if section_span is None:
        return []
    if isinstance(section_span, list):
        return list(section_span)
    return [section_span]


def _normalized_match_text(value: str) -> str:
    return fold_for_match(value)[0].strip()


def _at_sentence_or_span_boundary(source: str, start: int, ranges: list[tuple[int, int]]) -> bool:
    """True when `start` is the span start or follows . ! ? or ; inside the span."""
    region = None
    for lo, hi in ranges:
        if lo <= start <= hi:
            region = (lo, hi)
            break
    if region is None:
        return False
    index = start - 1
    while index >= region[0] and source[index].isspace():
        index -= 1
    if index < region[0]:
        return True
    return source[index] in _SENTENCE_STOP


# Words that are a heading label or a list marker, not the provision.
# Ordinals stay here so "§ 15 første og annet ledd" is still only a label.
# "oppheves" and "Przepisy" are not in this set, so those sentences remain.
_STRUCTURAL_WORDS = frozenset(
    {
        "art",
        "pkt",
        "ust",
        "ledd",
        "sec",
        "section",
        "del",
        "title",
        "og",
        "and",
        "of",
        "nr",
        "no",
        "nytt",
        "first",
        "second",
        "third",
        "fourth",
        "fifth",
        "sixth",
        "seventh",
        "eighth",
        "ninth",
        "tenth",
    }
) | frozenset(_ORDINAL.split("|"))
_LETTER_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
# Closed-class words. They do not make a short phrase into a provision.
# "and", "of", and "no" are already structural. "The Secretary shall" is
# one content word and stays under the floor. "final and conclusive" has two.
_FUNCTION_WORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "to",
        "or",
        "shall",
        "be",
        "not",
        "in",
        "for",
        "by",
        "with",
        "that",
        "this",
        "such",
        "any",
        "from",
        "on",
        "at",
        "as",
        "is",
        "are",
        "was",
        "were",
        "its",
        "their",
        "under",
        "into",
        "than",
        "may",
        "must",
        "will",
        "if",
        "it",
    }
)
# Polish closed-class words. "przepisy", "stosuje", and "oppheves" stay out
# so a real cross-reference sentence and a repeal still have a content word.
_FUNCTION_WORDS_PL = frozenset(
    {
        "aby",
        "albo",
        "ale",
        "ani",
        "aż",
        "az",
        "bez",
        "bo",
        "bowiem",
        "by",
        "być",
        "byc",
        "był",
        "byl",
        "była",
        "byla",
        "było",
        "bylo",
        "były",
        "byly",
        "będzie",
        "bedzie",
        "będą",
        "beda",
        "ci",
        "cię",
        "cie",
        "co",
        "czy",
        "czyli",
        "dla",
        "do",
        "gdy",
        "gdzie",
        "go",
        "ich",
        "im",
        "iż",
        "iz",
        "jak",
        "jako",
        "je",
        "jego",
        "jej",
        "jest",
        "jeśli",
        "jesli",
        "jeżeli",
        "jezeli",
        "już",
        "juz",
        "kto",
        "która",
        "ktora",
        "które",
        "ktore",
        "którego",
        "ktorego",
        "której",
        "ktorej",
        "który",
        "ktory",
        "których",
        "ktorych",
        "którym",
        "ktorym",
        "którzy",
        "ktorzy",
        "ku",
        "lecz",
        "lub",
        "mi",
        "mnie",
        "mogą",
        "moga",
        "może",
        "moze",
        "można",
        "mozna",
        "mu",
        "na",
        "nad",
        "nam",
        "nas",
        "nią",
        "nia",
        "nic",
        "nie",
        "niej",
        "nim",
        "niż",
        "niz",
        "od",
        "oraz",
        "po",
        "pod",
        "podczas",
        "przez",
        "przy",
        "również",
        "rowniez",
        "są",
        "sa",
        "się",
        "sie",
        "sobie",
        "ta",
        "tak",
        "także",
        "takze",
        "te",
        "tego",
        "tej",
        "temu",
        "ten",
        "też",
        "tez",
        "to",
        "tu",
        "tych",
        "tylko",
        "tym",
        "według",
        "wedlug",
        "we",
        "więc",
        "wiec",
        "wobec",
        "za",
        "zatem",
        "ze",
        "że",
        "zeby",
        "żeby",
        "jednak",
        "między",
        "miedzy",
        "itd",
        "itp",
        "np",
        "tj",
        "tzw",
    }
)
# Bokmål and the common nynorsk forms. "oppheves" is not here.
_FUNCTION_WORDS_NB = frozenset(
    {
        "alle",
        "annen",
        "annet",
        "andre",
        "at",
        "av",
        "bare",
        "berre",
        "bli",
        "blir",
        "blitt",
        "da",
        "då",
        "de",
        "dei",
        "deira",
        "den",
        "denne",
        "der",
        "deres",
        "desse",
        "det",
        "dette",
        "disse",
        "du",
        "dykk",
        "ein",
        "ei",
        "eit",
        "eller",
        "en",
        "enn",
        "er",
        "et",
        "etter",
        "for",
        "fordi",
        "fra",
        "frå",
        "før",
        "ha",
        "hadde",
        "han",
        "hans",
        "har",
        "hennar",
        "hennes",
        "her",
        "ho",
        "hos",
        "hvis",
        "hjå",
        "i",
        "ikke",
        "ikkje",
        "inn",
        "innen",
        "jo",
        "kan",
        "korleis",
        "kun",
        "kva",
        "kvifor",
        "man",
        "må",
        "med",
        "medan",
        "mellom",
        "men",
        "mot",
        "no",
        "noe",
        "noen",
        "noko",
        "nok",
        "nokre",
        "nå",
        "når",
        "også",
        "ogsa",
        "òg",
        "om",
        "opp",
        "oss",
        "over",
        "på",
        "pa",
        "samme",
        "same",
        "seg",
        "selv",
        "si",
        "sidan",
        "sin",
        "sine",
        "sitt",
        "sjøl",
        "skal",
        "slik",
        "som",
        "så",
        "saa",
        "til",
        "under",
        "uten",
        "utan",
        "var",
        "ved",
        "vel",
        "vil",
        "viss",
        "vår",
        "vårt",
        "våre",
        "være",
        "vært",
        "vert",
        "verte",
        "vore",
    }
)
# Generic legal boilerplate. These words do not count as content, so a quote
# that is only one of these phrases is not a ground. The Polish sentence
# "Przepisy art. 44 stosuje się odpowiednio." still has "przepisy".
_BOILERPLATE_PL = (
    ("wchodzi", "w", "życie"),
    ("wchodzi", "w", "zycie"),
    ("od", "dnia", "ogłoszenia"),
    ("od", "dnia", "ogloszenia"),
    ("stosuje", "się", "odpowiednio"),
    ("stosuje", "sie", "odpowiednio"),
)
_BOILERPLATE_NB = (
    ("i", "kraft", "straks"),
    ("trer", "i", "kraft"),
    ("trer", "i", "kraft", "straks"),
    ("kan", "gi", "overgangsregler"),
    ("kan", "gi", "overgangsbestemmelser"),
    ("kan", "gje", "overgangsreglar"),
    ("straffes", "på", "samme", "måte"),
    ("straffes", "pa", "samme", "mate"),
    ("straffast", "på", "same", "måte"),
    ("straffast", "pa", "same", "mate"),
    ("tek", "til", "å", "gjelde"),
    ("gjeld", "straks"),
    ("vert", "sett", "i", "kraft"),
    ("setjast", "i", "kraft"),
    ("setjast", "i", "verk"),
)


def quote_language(source: str, language: str | None) -> str | None:
    """``en``, ``pl``, ``nb``, or None when the language is unknown.

    None selects every function-word and boilerplate list. An explicit
    ``en``, ``pl``, or ``nb`` (``no`` and ``nn`` count as ``nb``) is kept.
    Anything else explicit, including an empty string, is unknown. With no
    argument, the bill text is detected, and an empty bill is unknown.
    """
    if language is not None:
        token = language.strip().lower()
        if token in {"en", "pl", "nb"}:
            return token
        if token in {"no", "nn"}:
            return "nb"
        return None
    if not (source or "").strip():
        return None
    from backend.language import detect_text_language

    return detect_text_language(source)


def _stops_for(language: str | None) -> frozenset[str]:
    if language == "pl":
        return _FUNCTION_WORDS_PL
    if language == "nb":
        return _FUNCTION_WORDS_NB
    if language == "en":
        return _FUNCTION_WORDS
    return _FUNCTION_WORDS | _FUNCTION_WORDS_PL | _FUNCTION_WORDS_NB


def _phrases_for(language: str | None) -> tuple[tuple[str, ...], ...]:
    if language == "pl":
        return _BOILERPLATE_PL
    if language == "nb":
        return _BOILERPLATE_NB
    if language == "en":
        return ()
    return _BOILERPLATE_PL + _BOILERPLATE_NB


def _boilerplate_indexes(words: list[str], language: str | None) -> set[int]:
    covered: set[int] = set()
    for phrase in _phrases_for(language):
        width = len(phrase)
        if width == 0 or width > len(words):
            continue
        for index in range(len(words) - width + 1):
            if tuple(words[index : index + width]) == phrase:
                covered.update(range(index, index + width))
    return covered


def _letter_words(value: str) -> list[str]:
    folded, _ends = fold_for_match(value)
    return [word.casefold() for word in _LETTER_WORD.findall(folded)]


def _is_structural_word(word: str) -> bool:
    if word in _STRUCTURAL_WORDS or len(word) == 1:
        return True
    return _roman_token(word.upper()) is not None


def _content_words(quote: str, language: str | None = "en") -> list[str]:
    """Letter-words that are not a label, a function word, or boilerplate.

    ``language`` None uses every list. English keeps the original list and
    has no boilerplate phrases.
    """
    words = _letter_words(quote)
    stops = _stops_for(language)
    covered = _boilerplate_indexes(words, language)
    return [
        word
        for index, word in enumerate(words)
        if index not in covered and word not in stops and not _is_structural_word(word)
    ]


def _boilerplate_only(quote: str, language: str | None) -> bool:
    """True when a boilerplate phrase is present and no content word remains."""
    words = _letter_words(quote)
    if not words or not _boilerplate_indexes(words, language):
        return False
    return not _content_words(quote, language)


def _pure_label_or_marker(quote: str) -> bool:
    """True for "2.", "Art. 2.", "Sec. 2.", "Del III", "pkt 1", "ledd."

    A word that is not a marker, number, roman numeral, or ordinal means the
    quote says something. "§ 9 Kort hjemmel" and "§ 38 syvende ledd oppheves."
    are not labels.
    """
    words = _letter_words(quote)
    if not words:
        return True
    return all(_is_structural_word(word) for word in words)


def _short_quote_has_content(quote: str, *, whole_span: bool, language: str | None) -> bool:
    """Real wording, not a list number, a section label, or bare boilerplate.

    The whole cited span may be a short heading with a few content words.
    A sentence under the character floor needs MIN_SHORT_QUOTE_WORDS
    letter-words, so "2." and "Art. 2." drop out and the one-line repeal
    and the Polish cross-reference stay. A quote that is only an
    entry-into-force, transitional-rule, or same-penalty phrase does not.
    """
    if _pure_label_or_marker(quote):
        return False
    if _boilerplate_only(quote, language):
        return False
    if whole_span:
        return True
    return len(_letter_words(quote)) >= MIN_SHORT_QUOTE_WORDS


def _hit_is_entire_line(source: str, start: int, end: int) -> bool:
    """True when the hit is one whole line and nothing else.

    A short official name on its own line stays under the section floor.
    A phrase inside a sentence, including one wrapped onto the next line,
    is not a whole line.
    """
    if start < 0 or end > len(source) or end <= start:
        return False
    if "\n" in source[start:end]:
        return False
    line_start = source.rfind("\n", 0, start) + 1
    line_end = source.find("\n", end)
    if line_end < 0:
        line_end = len(source)
    return source[line_start:line_end].strip() == source[start:end].strip()


def _accept_verbatim_phrase(
    quote: str,
    source: str,
    ranges: list[tuple[int, int]],
    folded_hits: list[tuple[int, int]],
    language: str | None,
) -> bool:
    """A short phrase grounds when it is verbatim inside the cited span.

    It does not have to be a sentence or sit at a sentence boundary, and it
    may occur more than once. It still needs MIN_SHORT_QUOTE_WORDS
    letter-words and MIN_PHRASE_CONTENT_WORDS words that are not labels,
    function words, or legal boilerplate. A quote that ends with . ! ? or ;
    stays on the sentence path, so a buried or repeated sentence does not
    slip through here. A hit that is an entire line by itself does not use
    this path: that is how a short title stays under the section floor.
    """
    stripped = quote.strip()
    if len(stripped) >= 1 and stripped[-1] in _SENTENCE_STOP:
        return False
    if len(_letter_words(quote)) < MIN_SHORT_QUOTE_WORDS:
        return False
    if len(_content_words(quote, language)) < MIN_PHRASE_CONTENT_WORDS:
        return False
    return any(
        _contained(hit[0], hit[1], ranges) and not _hit_is_entire_line(source, hit[0], hit[1])
        for hit in folded_hits
    )


def _accept_short_quote(
    quote: str,
    source: str,
    how: str,
    section_span: tuple[int, int] | list[tuple[int, int]] | None,
    folded_hits: list[tuple[int, int]],
    language: str | None,
) -> bool:
    """A short quote may ground when it is the whole cited span, one sentence,
    or a verbatim phrase in that span.

    The character floor still rejects a fragment. A quote that equals the
    cited span after the match fold is the whole provision, such as a
    one-line repeal, unless that span is only a list number or a heading
    label. A phrase such as "final and conclusive" grounds when it appears
    verbatim in the cited span and has real wording. A quote that is a
    complete sentence (it starts at a sentence or span boundary and ends
    with . ! ? or ;) is accepted only when that sentence occurs once inside
    the cited span and it has real wording. An ellipsis or a truncation
    prefix stays under the fragment floor.
    """
    if how in {"ellipsis", "truncation_prefix"}:
        return False
    ranges = _span_ranges(section_span)
    if not ranges:
        return False
    if len(ranges) == 1 and _normalized_match_text(quote) == _normalized_match_text(
        source[ranges[0][0] : ranges[0][1]]
    ):
        return _short_quote_has_content(quote, whole_span=True, language=language)
    if not _short_quote_has_content(quote, whole_span=False, language=language):
        return False
    if _accept_verbatim_phrase(quote, source, ranges, folded_hits, language):
        return True
    stripped = quote.strip()
    # A run of the same mark is padding or an ellipsis, not a sentence.
    if (
        len(stripped) < 2
        or stripped[-1] not in _SENTENCE_STOP
        or stripped[-2] == stripped[-1]
    ):
        return False
    hits = [hit for hit in folded_hits if _contained(hit[0], hit[1], ranges)]
    if len(hits) != 1:
        return False
    return _at_sentence_or_span_boundary(source, hits[0][0], ranges)


def title_quote_meets_minimum(value: str) -> bool:
    """Shorter floor for a title quote. Section quotes do not use this."""
    length, alnum = _length_counts(value)
    return length >= MIN_TITLE_CHARS and alnum >= MIN_TITLE_ALNUM


def title_inside_quote(title: str, quote: str) -> bool:
    """True when the title wording appears inside its quote.

    Both sides go through the quote matcher: NFKC (œ and Œ kept), then
    `_MATCH_FOLD`, then the same whitespace and hyphen rules as a quote.
    Case is folded after that, so capitalization alone does not separate a
    title from the bill's wording. The length floor's allowlist is not
    applied here.
    """
    normalized_title = fold_for_match(title)[0].casefold()
    normalized_quote = fold_for_match(quote)[0].casefold()
    return bool(normalized_title.strip()) and normalized_title in normalized_quote


def _quote_candidates(quote: str) -> list[str]:
    stripped = quote.strip()
    seeds = [quote] if quote == stripped else [quote, stripped]
    expanded: list[str] = []
    seen: set[str] = set()
    for candidate in seeds:
        variants = [candidate]
        if "\r\n" in candidate:
            variants.append(candidate.replace("\r\n", "\n"))
        if "\n" in candidate:
            variants.append(candidate.replace("\n", "\r\n"))
        for variant in variants:
            if variant not in seen:
                seen.add(variant)
                expanded.append(variant)
    return expanded


def _straddle_cut(
    start: int,
    end: int,
    search_in: list[tuple[int, int]],
    covered: list[tuple[int, int]],
    section_span: tuple[int, int] | list[tuple[int, int]] | None,
    source_len: int,
) -> int | None:
    """Covered-range end that this hit runs past, when the prefix was sent.

    The hit has to start inside the analyzed text and reach that boundary.
    The rest of the hit has to stay inside the cited section when there is
    one. A match that merely crosses into the next section is not a
    truncation. A match that ends at the boundary is contained and is not
    handled here.
    """
    if end <= start:
        return None
    if isinstance(section_span, list):
        if not _contained(start, end, section_span):
            return None
    elif section_span is not None and not (section_span[0] <= start and end <= section_span[1]):
        return None
    for lo, hi in covered:
        if hi >= source_len or not (lo <= start < hi < end):
            continue
        if _contained(start, hi, search_in):
            return hi
    return None


def _overlap_meets_minimum(source: str, start: int, cut: int, *, for_title: bool) -> bool:
    if cut <= start:
        return False
    prefix = source[start:cut]
    if for_title:
        return title_quote_meets_minimum(prefix)
    return quote_meets_minimum(prefix)


def _ungrounded(quote: str, start: Any, end: Any, reason: str) -> dict[str, Any]:
    return {
        "quote": quote.strip() if isinstance(quote, str) else "",
        "quote_start": start if _is_int(start) else None,
        "quote_end": end if _is_int(end) else None,
        "grounded": False,
        "grounding_reason": reason,
    }


def _wider_part_span(
    cited: str,
    spans: list[dict[str, Any]],
    inner: tuple[int, int] | None,
) -> tuple[int, int] | None:
    """The roman part that contains `inner`, when the citation names that part.

    ``Del II – § 37 a`` is the paragraph span when the quote sits there, and
    the part span when the quote also includes the part's enacting line.
    A citation that does not name a part is not widened.
    """
    if inner is None:
        return None
    # ``II (§ 37 a)`` names part II once the bill has that part. The widening
    # rule then keeps the enacting line above the paragraph.
    cited = _citation_text(_prefix_bare_part(cited, spans))
    key = section_label_key(cited)
    if not key or key[0][0] != "part":
        return None
    part_key = (key[0],)
    matches = [span for span in spans if span.get("key") == part_key]
    body = [span for span in matches if not span.get("in_toc")]
    if len(body) == 1:
        matches = body
    if len(matches) != 1:
        return None
    part = matches[0]
    region = (part["start"], part["end"])
    if region == inner:
        return None
    if not (region[0] <= inner[0] and inner[1] <= region[1]):
        return None
    return region


def _ground_outside_excerpt(
    quote: str,
    source: str,
    folded_source: str,
    ends: list[int],
    *,
    analyzed_area: list[tuple[int, int]],
    section_span: tuple[int, int] | list[tuple[int, int]] | None,
    for_title: bool,
    language: str | None,
) -> dict[str, Any] | None:
    """A verbatim hit in the fetched bill that the excerpt did not contain.

    The cited span is the search area when there is one. Otherwise the whole
    bill is. A hit already inside the analyzed excerpt is left to the caller.
    The same length, sentence, and phrase rules apply. A miss returns None
    so the caller can name the real reason.
    """
    area = _span_ranges(section_span) if section_span is not None else [(0, len(source))]
    if not area:
        return None
    too_short: dict[str, Any] | None = None
    for candidate in _quote_candidates(quote):
        folded_hits = _folded_hits(source, candidate, ends, folded_source)
        ellipsis_hits = _ellipsis_hits(folded_source, ends, candidate)
        for how, hits in (("exact", folded_hits), ("ellipsis", ellipsis_hits)):
            for hit in hits:
                if not _contained(hit[0], hit[1], area):
                    continue
                if analyzed_area and _contained(hit[0], hit[1], analyzed_area):
                    continue
                meets = title_quote_meets_minimum(candidate) if for_title else quote_meets_minimum(candidate)
                if not meets and (
                    for_title
                    or how == "ellipsis"
                    or not _accept_short_quote(
                        candidate, source, how, section_span, folded_hits, language
                    )
                ):
                    too_short = _ungrounded(candidate, hit[0], hit[1], "quote_too_short")
                    continue
                return {
                    "quote": candidate,
                    "quote_start": hit[0],
                    "quote_end": hit[1],
                    # Exists in the bill, but the model never saw it: not grounded.
                    "grounded": False,
                    "grounding_reason": "outside_analyzed_part",
                }
    return too_short


def accept_quote(
    quote: Any,
    source: str,
    start: Any = None,
    end: Any = None,
    *,
    covered: list[tuple[int, int]] | None = None,
    cited_section: str | None = None,
    spans: list[dict[str, Any]] | None = None,
    for_title: bool = False,
    language: str | None = None,
) -> dict[str, Any]:
    """Ground a claim quote.

    `cited_section` set: the quote must fall inside that heading's span.
    Unmatched and ambiguous ids are refused. `covered` is the character
    ranges actually sent to the model. A verbatim hit in the rest of the
    fetched bill is not grounded (the model never saw it); its reason is
    ``outside_analyzed_part``.
    A hit under the length floor is not grounded either, unless it is the
    whole cited span, one complete sentence that occurs once in that span,
    or a verbatim phrase of at least three words with two content words in
    that span. Function words and legal boilerplate follow the bill language.
    An unknown language uses every list. A bracketed section is combined with the outer cite, so
    ``Del I (§ 44)`` is § 44 inside Del I.
    The search folds NFKC (œ and Œ kept), curly quotes, Govinfo `` and '',
    dashes, and a few ligatures (ff, fi, fl, ffi, ffl, st, and ij). It does
    not fold œ. Runs of whitespace, including newlines and Unicode spaces,
    collapse to one space. A soft hyphen is dropped. A line-break hyphen
    joins only under the syllable rule in `fold_for_match`. A `...` or `…`
    in the quote may stand for one gap when each fragment is long enough
    and appears in order. A hit is mapped back onto the original characters,
    so the span still contains the newline or hyphen that was folded away.
    A quote that is in the bill and runs past the end of the analyzed
    excerpt is accepted when a long enough prefix sits in that excerpt and
    the match reaches the truncation boundary. A quote that is only in the
    omitted tail is verbatim in the bill but was never sent to the model, so
    it is not grounded. The reason is ``outside_analyzed_part`` so the UI can
    say the quote came from outside the analyzed part.
    """
    claimed_start = start if _is_int(start) else None
    claimed_end = end if _is_int(end) else None
    language = quote_language(source, language)
    if not isinstance(quote, str) or not visible_text(quote):
        return _ungrounded(quote if isinstance(quote, str) else "", claimed_start, claimed_end, "missing_quote")

    covered_ranges = list(covered) if covered is not None else [(0, len(source))]
    allow_wider = False
    if cited_section is not None:
        status, ranges, allow_wider = _resolve_cited_ranges(cited_section, source, spans or [])
        if status != "ok" or not ranges:
            return _ungrounded(quote, claimed_start, claimed_end, status)
        search_in: list[tuple[int, int]] = []
        for region in ranges:
            search_in.extend(_intersect(region, covered_ranges))
        section_span: tuple[int, int] | list[tuple[int, int]] | None = ranges
    else:
        search_in = list(covered_ranges)
        section_span = None

    # must_overlap is the inner paragraph when the search has been widened to
    # the roman part. A quote of the enacting line plus that paragraph still
    # matches. A quote from another paragraph in the same part does not.
    attempts: list[
        tuple[
            list[tuple[int, int]],
            tuple[int, int] | list[tuple[int, int]] | None,
            tuple[int, int] | None,
        ]
    ] = [(search_in, section_span, None)]
    if (
        cited_section is not None
        and allow_wider
        and isinstance(section_span, list)
        and len(section_span) == 1
    ):
        wider = _wider_part_span(cited_section, spans or [], section_span[0])
        if wider is not None:
            attempts.append((_intersect(wider, covered_ranges), [wider], section_span[0]))
    primary_span = section_span
    analyzed_area = list(attempts[0][0])
    folded_source, ends = fold_for_match(source)

    def _in_attempt(start: int, end: int, area: list[tuple[int, int]], overlap: tuple[int, int] | None) -> bool:
        if not _contained(start, end, area):
            return False
        if overlap is not None and not _overlaps(start, end, overlap):
            return False
        return True

    for search_in, section_span, must_overlap in attempts:
        for candidate in _quote_candidates(quote):
            raw_hits = _hits(source, candidate)
            folded_hits = _folded_hits(source, candidate, ends, folded_source)
            ellipsis_hits = _ellipsis_hits(folded_source, ends, candidate)
            chosen: tuple[int, int] | None = None
            how = "exact"
            if (
                claimed_start is not None
                and claimed_end is not None
                and (claimed_start, claimed_end) in raw_hits
                and _in_attempt(claimed_start, claimed_end, search_in, must_overlap)
            ):
                chosen = (claimed_start, claimed_end)
                how = "exact_offset"
            else:
                for hit in folded_hits:
                    if _in_attempt(hit[0], hit[1], search_in, must_overlap):
                        chosen = hit
                        break
                if chosen is None:
                    for hit in ellipsis_hits:
                        if _in_attempt(hit[0], hit[1], search_in, must_overlap):
                            chosen = hit
                            how = "ellipsis"
                            break
                if chosen is None:
                    for hit in folded_hits + ellipsis_hits:
                        if must_overlap is not None and not _overlaps(hit[0], hit[1], must_overlap):
                            continue
                        cut = _straddle_cut(
                            hit[0], hit[1], search_in, covered_ranges, section_span, len(source)
                        )
                        if cut is None or not _overlap_meets_minimum(
                            source, hit[0], cut, for_title=for_title
                        ):
                            continue
                        chosen = hit
                        how = "truncation_prefix"
                        break
            if chosen is None:
                continue
            meets = title_quote_meets_minimum(candidate) if for_title else quote_meets_minimum(candidate)
            if not meets and (
                for_title
                or not _accept_short_quote(
                    candidate, source, how, section_span, folded_hits, language
                )
            ):
                return _ungrounded(candidate, chosen[0], chosen[1], "quote_too_short")
            return {
                "quote": candidate,
                "quote_start": chosen[0],
                "quote_end": chosen[1],
                "grounded": True,
                "grounding_reason": how,
            }

    # The analyzed excerpt missed it. The full fetched bill still counts.
    outside = _ground_outside_excerpt(
        quote,
        source,
        folded_source,
        ends,
        analyzed_area=analyzed_area,
        section_span=primary_span,
        for_title=for_title,
        language=language,
    )
    if outside is not None:
        return outside

    # No acceptable hit. Say why, using the stripped quote as the thing we looked for.
    section_span = primary_span
    in_section = section_span if isinstance(section_span, list) else (
        [section_span] if section_span is not None else []
    )
    stripped = quote.strip()
    anywhere = _folded_hits(source, stripped, ends, folded_source)
    anywhere.extend(_ellipsis_hits(folded_source, ends, stripped))
    if cited_section is not None and in_section and any(
        _contained(hit[0], hit[1], in_section) for hit in anywhere
    ):
        return _ungrounded(quote, claimed_start, claimed_end, "quote_outside_analyzed_text")
    if cited_section is not None and anywhere:
        return _ungrounded(quote, claimed_start, claimed_end, "quote_not_in_section")
    if anywhere:
        return _ungrounded(quote, claimed_start, claimed_end, "quote_outside_analyzed_text")
    return _ungrounded(quote, claimed_start, claimed_end, "quote_not_in_source")


def _attach(item: dict[str, Any], located: dict[str, Any]) -> None:
    item["quote"] = located["quote"]
    item["quote_start"] = located["quote_start"]
    item["quote_end"] = located["quote_end"]
    item["grounded"] = located["grounded"]
    item["grounding_reason"] = located["grounding_reason"]
    item["withheld_from_avatar"] = not located["grounded"]


def _as_ranges(covered: list[tuple[int, int]] | list[list[int]] | None, source_len: int) -> list[tuple[int, int]]:
    if not covered:
        return [(0, source_len)]
    ranges = []
    for item in covered:
        if len(item) != 2:
            continue
        start, end = int(item[0]), int(item[1])
        if end > start:
            ranges.append((start, end))
    return ranges or [(0, source_len)]


# A capital after a lowercase word is a proper name. Title Case in a heading
# is not: the previous word is itself capitalised. Acronyms and compounds
# such as Mattilsynet count even at the start of a sentence.
_NAME_TOKEN = re.compile(r"[^\W\d_]+", re.UNICODE)
_NAME_INTRODUCERS = frozenset(
    {
        "al",
        "da",
        "das",
        "de",
        "den",
        "der",
        "det",
        "di",
        "die",
        "du",
        "el",
        "la",
        "le",
        "the",
        "van",
        "von",
    }
)
_NAME_PARTICLES = frozenset(
    {
        "af",
        "al",
        "av",
        "bin",
        "da",
        "de",
        "del",
        "der",
        "di",
        "du",
        "of",
        "van",
        "von",
    }
)
_ORG_TAILS = (
    "departementet",
    "direktoratet",
    "etaten",
    "fabrikken",
    "foretaket",
    "nemnda",
    "ombudet",
    "selskapet",
    "styret",
    "tilsynet",
    "verket",
)
_NAME_STOPS = _FUNCTION_WORDS | _FUNCTION_WORDS_PL | _FUNCTION_WORDS_NB


def _org_compound(word: str) -> bool:
    folded = word.casefold()
    return any(len(folded) > len(tail) and folded.endswith(tail) for tail in _ORG_TAILS)


def _is_acronym(word: str) -> bool:
    if len(word) < 2 or not word.isupper():
        return False
    return _roman_token(word) is None


def _has_inner_capital(word: str) -> bool:
    return any(char.isupper() for char in word[1:])


def _skip_name_word(word: str) -> bool:
    folded = word.casefold()
    if len(folded) < 2:
        return True
    if folded in _NAME_STOPS or _is_structural_word(folded):
        return True
    return _roman_token(word.upper()) is not None


def _name_tokens(text: str) -> list[tuple[str, bool]]:
    tokens: list[tuple[str, bool]] = []
    last_end = 0
    for match in _NAME_TOKEN.finditer(text or ""):
        gap = text[last_end : match.start()]
        sentence_initial = not tokens or bool(re.search(r"[.!?;\n]", gap))
        tokens.append((match.group(0), sentence_initial))
        last_end = match.end()
    return tokens


def _starts_name(word: str, prev: str | None, sentence_initial: bool) -> bool:
    if _skip_name_word(word):
        return False
    if _is_acronym(word) or _has_inner_capital(word) or _org_compound(word):
        return True
    if not word[0].isupper() or len(word) < 3:
        return False
    return prev is not None and prev[:1].islower() and not sentence_initial


def _name_spans(text: str) -> list[str]:
    """Proper-noun and organisation spans in reading order."""
    tokens = _name_tokens(text)
    spans: list[str] = []
    index = 0
    while index < len(tokens):
        word, sentence_initial = tokens[index]
        prev = tokens[index - 1][0] if index else None
        start = None
        if _starts_name(word, prev, sentence_initial):
            start = index
        elif sentence_initial and word.casefold() in _NAME_INTRODUCERS and index + 1 < len(tokens):
            # "The Secretary" can start a name. "Det presise nivået" cannot:
            # a sentence-initial article plus ordinary lowercase words is not
            # an organisation. A mid-sentence "Den norske snusfabrikken" still
            # starts at "Den" because a lowercase word precedes it.
            nxt, nxt_initial = tokens[index + 1]
            if not nxt_initial and nxt[:1].isupper() and not _skip_name_word(nxt):
                start = index
        if start is None:
            index += 1
            continue
        end = start + 1
        while end < len(tokens):
            nxt, nxt_initial = tokens[end]
            if nxt_initial:
                break
            if _starts_name(nxt, tokens[end - 1][0], False) or (
                nxt[:1].isupper() and not _skip_name_word(nxt)
            ):
                end += 1
                continue
            folded = nxt.casefold()
            if (
                folded in _NAME_PARTICLES
                and end + 1 < len(tokens)
                and not tokens[end + 1][1]
                and tokens[end + 1][0][:1].isupper()
                and not _skip_name_word(tokens[end + 1][0])
            ):
                end += 1
                continue
            if (
                tokens[start][0].casefold() in _NAME_INTRODUCERS
                and nxt[:1].islower()
                and not _skip_name_word(nxt)
                and len(folded) > 2
            ):
                end += 1
                continue
            break
        words = [tokens[pos][0] for pos in range(start, end)]
        if not (len(words) == 1 and words[0].casefold() in _NAME_INTRODUCERS | _NAME_STOPS):
            spans.append(" ".join(words))
        index = end
    return spans


def _folded_has_phrase(folded_bill: str, phrase: str) -> bool:
    if not phrase:
        return False
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", folded_bill) is not None


def names_missing_from_bill(text: str, source: str, folded_bill: str | None = None) -> list[str]:
    """Proper names and organisations in `text` that the bill does not contain.

    Matching uses the quote fold, then casefold, so a blank line or a change
    of capitals does not hide a name that is in the bill. A span is missing
    when the span itself is absent and at least one of its name words is too.
    """
    if not (text or "").strip():
        return []
    if folded_bill is None:
        folded_bill = fold_for_match(source or "")[0].casefold()
    missing: list[str] = []
    seen: set[str] = set()
    for span in _name_spans(text):
        folded_span = fold_for_match(span)[0].casefold()
        if _folded_has_phrase(folded_bill, folded_span):
            continue
        pieces = [piece for piece in folded_span.split() if piece not in _NAME_PARTICLES]
        pieces = [piece for piece in pieces if piece not in _NAME_INTRODUCERS and piece not in _NAME_STOPS]
        pieces = [piece for piece in pieces if not _is_structural_word(piece)]
        if pieces and all(_folded_has_phrase(folded_bill, piece) for piece in pieces):
            continue
        if not pieces or any(not _folded_has_phrase(folded_bill, piece) for piece in pieces):
            key = folded_span
            if key not in seen:
                seen.add(key)
                missing.append(span)
    return missing


def _mark_names(item: dict[str, Any], text: str, folded_bill: str, *, withhold: bool) -> None:
    missing = names_missing_from_bill(text, "", folded_bill)
    if not missing:
        return
    item["names_not_in_bill"] = missing
    if withhold and item.get("grounded") is True:
        item["grounded"] = False
        item["grounding_reason"] = "name_not_in_bill"
        item["withheld_from_avatar"] = True


def apply_grounding(
    data: dict[str, Any],
    source: str,
    covered_ranges: list[tuple[int, int]] | list[list[int]] | None = None,
    language: str | None = None,
) -> dict[str, Any]:
    """Mark every claim. Does not drop claims; sets withheld_from_avatar.

    Section summaries and red flags are checked inside the heading they cite.
    The plain summary, the title, and beneficiary claims have no section id,
    so they are checked against the whole fetched bill. A hit outside the
    excerpt sent to the model is not grounded; its reason is ``outside_analyzed_part``.
    A proper name in a beneficiary claim that is not in the bill withholds
    that claim even when its quote is verbatim. The same name in a section,
    a red flag, the summary, or the title is recorded and does not change
    quote grounding, so it does not force the Avatar to abstain. An open
    question that names someone absent from the bill is marked and is not a
    finding. An ungrounded high-severity flag on a section blocks a yes or no
    on it (see `section_block_reason`).
    """
    covered = _as_ranges(covered_ranges, len(source))
    spans = bill_section_spans(source)
    resolved = quote_language(source, language)
    # "" keeps an explicit unknown language on the strictest list. None would
    # make accept_quote detect the bill again.
    quote_lang = resolved if resolved is not None else ""
    folded_bill = fold_for_match(source)[0].casefold()

    def in_section(cited: str, quote: Any, start: Any, end: Any) -> dict[str, Any]:
        return accept_quote(
            quote,
            source,
            start,
            end,
            covered=covered,
            cited_section=cited,
            spans=spans,
            language=quote_lang,
        )

    def in_document(quote: Any, start: Any = None, end: Any = None, *, for_title: bool = False) -> dict[str, Any]:
        return accept_quote(
            quote, source, start, end, covered=covered, for_title=for_title, language=quote_lang
        )

    for section in data["sections"]:
        _attach(
            section,
            in_section(
                str(section.get("section_id", "")),
                section.get("quote", ""),
                section.get("quote_start"),
                section.get("quote_end"),
            ),
        )
        _mark_names(
            section,
            f"{section.get('heading', '')}\n{section.get('summary', '')}",
            folded_bill,
            withhold=False,
        )
    for flag in data["red_flags"]:
        _attach(
            flag,
            in_section(
                str(flag.get("section", "")),
                flag.get("quote", ""),
                flag.get("quote_start"),
                flag.get("quote_end"),
            ),
        )
        _mark_names(flag, str(flag.get("description", "")), folded_bill, withhold=False)

    claims: list[dict[str, Any]] = []
    normalized: dict[str, list[str]] = {group: [] for group in _BENEFICIARY_GROUPS}
    for group in _BENEFICIARY_GROUPS:
        for item in data["beneficiaries"].get(group, []):
            if isinstance(item, str):
                claim_text, quote, start, end = item, "", None, None
            else:
                claim_text = item.get("claim", "")
                quote = item.get("quote", "")
                start = item.get("quote_start")
                end = item.get("quote_end")
            located = in_document(quote, start, end)
            normalized[group].append(claim_text)
            record = {"group": group, "claim": claim_text}
            _attach(record, located)
            _mark_names(record, str(claim_text), folded_bill, withhold=True)
            claims.append(record)
    data["beneficiaries"] = normalized
    data["beneficiary_claims"] = claims

    summary_located = in_document(data.get("plain_summary_quote", ""))
    data["plain_summary_quote"] = summary_located["quote"]
    data["plain_summary_grounded"] = summary_located["grounded"]
    data["plain_summary_grounding_reason"] = summary_located["grounding_reason"]

    title_located = in_document(data.get("title_quote", ""), for_title=True)
    if title_located.get("grounded") and not title_inside_quote(
        str(data.get("title") or ""), str(title_located.get("quote") or "")
    ):
        title_located = {
            **title_located,
            "grounded": False,
            "grounding_reason": "title_not_in_quote",
        }
    data["title_quote"] = title_located["quote"]
    data["title_grounded"] = title_located["grounded"]
    data["title_grounding_reason"] = title_located["grounding_reason"]
    title_names = names_missing_from_bill(str(data.get("title") or ""), source, folded_bill)
    if title_names:
        data["title_names_not_in_bill"] = title_names
    summary_names = names_missing_from_bill(str(data.get("plain_summary") or ""), source, folded_bill)
    if summary_names:
        data["plain_summary_names_not_in_bill"] = summary_names

    question_marks: list[dict[str, Any]] = []
    for question in data.get("open_questions") or []:
        if not isinstance(question, str):
            continue
        missing = names_missing_from_bill(question, source, folded_bill)
        mark: dict[str, Any] = {"text": question, "grounded": not missing}
        if missing:
            mark["grounded"] = False
            mark["grounding_reason"] = "name_not_in_bill"
            mark["names_not_in_bill"] = missing
            mark["withheld_from_avatar"] = True
        question_marks.append(mark)
    data["open_question_marks"] = question_marks

    high = [
        flag
        for flag in data["red_flags"]
        if flag["grounded"] is False and flag.get("severity") == "high"
    ]
    data["grounding"] = {
        "policy": "verbatim_in_cited_section",
        "min_quote_chars": MIN_QUOTE_CHARS,
        "sections_total": len(data["sections"]),
        "sections_ungrounded": sum(1 for s in data["sections"] if s["grounded"] is False),
        "red_flags_total": len(data["red_flags"]),
        "red_flags_ungrounded": sum(1 for f in data["red_flags"] if f["grounded"] is False),
        "beneficiary_claims_total": len(claims),
        "beneficiary_claims_ungrounded": sum(1 for c in claims if c["grounded"] is False),
        "high_severity_ungrounded_flags": len(high),
        "plain_summary_grounded": data["plain_summary_grounded"],
        "title_grounded": data["title_grounded"],
        "open_questions_ungrounded": sum(1 for mark in question_marks if mark.get("grounded") is False),
    }
    return data


def _part_ranges(text: str) -> list[tuple[int, int]]:
    """Contiguous ranges covering the bill. Empty when fewer than two headings."""
    matches = _heading_matches(text)
    if len(matches) < 2:
        return []
    starts = [0]
    for match in matches:
        if match.start() not in starts:
            starts.append(match.start())
    ranges: list[tuple[int, int]] = []
    for index, start in enumerate(starts):
        end = starts[index + 1] if index + 1 < len(starts) else len(text)
        if end > start:
            ranges.append((start, end))
    return ranges if len(ranges) >= 2 else []


def split_on_headings(text: str) -> list[str]:
    """Split into preamble-plus-section chunks. Empty when fewer than two headings."""
    return [text[start:end] for start, end in _part_ranges(text)]


def plan_passes(text: str, limit: int) -> tuple[list[str], dict[str, Any]]:
    """Decide what text is sent to the model.

    A bill that fits in one pass is sent whole. A longer bill is split on
    section headings when every character can be sent. Otherwise the tail
    that does not fit is cut, the historical truncation marker is appended,
    and the result is blocking: callers must not treat the analysis as complete.
    """
    original = len(text)
    base = {
        "original_chars": original,
        "chunks": 1,
        "chunked": False,
        "truncated": False,
        "blocking": False,
        "analyzed_chars": original,
        "covered_ranges": [[0, original]],
        "message": "",
    }
    if original <= limit:
        return [text], base

    part_ranges = _part_ranges(text)
    if len(part_ranges) < 2:
        clipped = text[:limit] + TRUNCATION_MARKER
        base.update(
            {
                "truncated": True,
                "blocking": True,
                "analyzed_chars": limit,
                "covered_ranges": [[0, limit]],
                "message": (
                    "This bill is longer than the single-pass limit and has no section "
                    "headings to split on. The tail was not analyzed. The analysis is "
                    "incomplete, and the Avatar will not cast a yes or no vote."
                ),
            }
        )
        return [clipped], base

    chunks: list[str] = []
    current_parts: list[str] = []
    current_ranges: list[tuple[int, int]] = []
    covered: list[list[int]] = []
    any_truncated = False

    def flush() -> None:
        nonlocal current_parts, current_ranges
        if not current_parts:
            return
        chunks.append("".join(current_parts))
        covered.extend([[start, end] for start, end in current_ranges])
        current_parts = []
        current_ranges = []

    for start, end in part_ranges:
        part = text[start:end]
        if len(part) > limit:
            flush()
            chunks.append(part[:limit] + TRUNCATION_MARKER)
            covered.append([start, start + limit])
            any_truncated = True
            continue
        current_len = sum(range_end - range_start for range_start, range_end in current_ranges)
        if current_ranges and current_len + len(part) > limit:
            flush()
        current_parts.append(part)
        current_ranges.append((start, end))
    flush()

    analyzed = 0
    for chunk in chunks:
        if chunk.endswith(TRUNCATION_MARKER):
            analyzed += len(chunk) - len(TRUNCATION_MARKER)
        else:
            analyzed += len(chunk)

    info = {
        "original_chars": original,
        "chunks": len(chunks),
        "chunked": len(chunks) > 1,
        "analyzed_chars": analyzed,
        "covered_ranges": covered,
    }
    if any_truncated:
        info.update(
            {
                "truncated": True,
                "blocking": True,
                "message": (
                    "Part of this bill still exceeded the single-pass limit after "
                    "splitting on section headings. The omitted tail was not analyzed. "
                    "The analysis is incomplete, and the Avatar will not cast a yes or no vote."
                ),
            }
        )
    else:
        info.update(
            {
                "truncated": False,
                "blocking": False,
                "message": (
                    f"This bill was longer than one pass and was analyzed in {len(chunks)} "
                    "section chunks. No text was dropped."
                ),
            }
        )
    return chunks, info


def prompt_title(analysis: dict[str, Any]) -> str:
    """Title safe to place in a model prompt.

    An explicit `title_grounded: false` means the model-written title has no
    verified quote. Those prompts say "Bill under review" instead. A missing
    key is an older saved analysis and keeps its title.
    """
    if analysis.get("title_grounded") is False:
        return "Bill under review"
    title = analysis.get("title")
    if isinstance(title, str) and title.strip():
        return title
    return "Bill under review"


def downstream_sections(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    """Sections that were not explicitly marked ungrounded.

    A missing `grounded` key is left in place so older saved analyses still
    flow through. The analyzer always sets the key.
    """
    out = []
    for section in analysis.get("sections") or []:
        if isinstance(section, dict) and section.get("grounded") is not False:
            out.append(section)
    return out


def ungrounded_high_severity_flags(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    flags = []
    for flag in analysis.get("red_flags") or []:
        if not isinstance(flag, dict):
            continue
        if flag.get("grounded") is False and str(flag.get("severity", "")).lower() == "high":
            flags.append(flag)
    return flags


def _norm_section(value: str) -> str:
    text = re.sub(r"[^a-z0-9]+", " ", value.lower())
    text = re.sub(r"\b(?:section|sec)\b", " ", text)
    return re.sub(r"\s+", "", text)


def flag_targets_all(section: str) -> bool:
    return section.strip().lower() in _ALL_TARGETS


def same_section(left_id: str, right_id: str) -> bool:
    """True when two section ids are the same label, ignoring 'Sec.' formatting.

    Unlike `flag_covers`, the words "multiple" and "whole_bill" do not match
    every id. This is for pairing a vote with a section, not for reading a flag.
    """
    if (left_id or "").strip() and (left_id or "").strip().lower() == (right_id or "").strip().lower():
        return True
    left = _norm_section(left_id or "")
    right = _norm_section(right_id or "")
    return bool(left) and left == right


def flag_covers(flag_section: str, section_id: str) -> bool:
    """True when a flag's section label refers to this section id."""
    raw = (flag_section or "").strip().lower()
    if raw in _ALL_TARGETS:
        return True
    return same_section(flag_section or "", section_id or "")


def grounding_phrase(reason: str) -> str:
    """Short abstain label for a grounding_reason.

    The four vote-facing labels are "quote not found", "section mismatch",
    "comparison unavailable", and "models disagree". Comparison phrases are
    applied by the vote policy. This helper covers the quote check.
    """
    key = (reason or "").strip().lower()
    if key in {"quote_not_in_section", "section_unmatched", "section_ambiguous"}:
        return "section mismatch"
    if key == "quote_too_short":
        return "quote too short"
    if key == "name_not_in_bill":
        return "name not in bill"
    return "quote not found"


def section_block_reason(analysis: dict[str, Any], section_id: str) -> str:
    """Why this section must not receive a yes or no. Empty when it may.

    Both an ungrounded section summary and an ungrounded high-severity flag
    aimed at the section block the vote. (The other track lets an ungrounded
    flag through; this track keeps the stricter rule: a serious warning that
    cannot be checked must not be outvoted by a yes.)
    """
    reasons: list[str] = []
    matched: dict[str, Any] | None = None
    for section in analysis.get("sections") or []:
        if not isinstance(section, dict):
            continue
        sid = str(section.get("section_id", ""))
        if sid == section_id or same_section(sid, section_id):
            matched = section
            break
    if matched is not None and matched.get("grounded") is False:
        phrase = grounding_phrase(str(matched.get("grounding_reason") or ""))
        reasons.append(f"Section summary is ungrounded ({phrase}).")
    for flag in ungrounded_high_severity_flags(analysis):
        target = str(flag.get("section") or "")
        covers = flag_covers(target, section_id)
        if matched is not None:
            covers = covers or flag_covers(target, str(matched.get("section_id", "")))
        if covers:
            label = flag.get("type") or "flag"
            phrase = grounding_phrase(str(flag.get("grounding_reason") or ""))
            reasons.append(
                f"Ungrounded high-severity flag ({label}) refers to this section ({phrase}) and was withheld."
            )
            break
    if not reasons:
        return ""
    return " ".join(reasons) + " The Avatar did not cast a yes or no."


def withheld_payload(analysis: dict[str, Any]) -> dict[str, Any]:
    """Ungrounded material the API and UI should show, not hide."""
    sections = [
        str(section.get("section_id"))
        for section in analysis.get("sections") or []
        if isinstance(section, dict) and section.get("grounded") is False
    ]
    flags = []
    for flag in ungrounded_high_severity_flags(analysis):
        flags.append(
            {
                "type": flag.get("type", ""),
                "section": flag.get("section", ""),
                "description": flag.get("description", ""),
                "quote": flag.get("quote", ""),
                "grounding_reason": flag.get("grounding_reason", ""),
            }
        )
    return {"sections": sections, "high_severity_flags": flags}
