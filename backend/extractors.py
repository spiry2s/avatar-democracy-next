"""
Text extraction from bill sources: raw text, official URLs, and uploaded PDFs.

URL fetches go through ``backend.bill_fetch``. Only the hosts in
``OFFICIAL_BILL_HOSTS`` are retrieved, and the TCP connection is pinned to
a public address that this process resolved itself.
"""

from __future__ import annotations

import io
import re
import unicodedata

from backend.bill_fetch import (
    MAX_DOWNLOAD_BYTES,
    MSG_TYPE,
    MSG_UNSUPPORTED,
    BillSourceError,
    fetch_official_document,
)

# The analyzer refuses anything shorter than this. A PDF under the floor is
# treated as a scan (no text layer) rather than as a short bill.
MIN_BILL_CHARS = 100
# Uploaded files use the same cap as a fetched bill link (issue #10).
MAX_UPLOAD_BYTES = MAX_DOWNLOAD_BYTES
MSG_UPLOAD_TOO_BIG = (
    "That file is larger than 15 MB. "
    "Paste the bill text, or upload a smaller file."
)
# A sparse official page can be a few hundred characters after header
# stripping. 300 pages can stop short of a 300_000-character bill.
# The page cap is only a backstop; PDF_MAX_CHARS is the character cap.
PDF_MAX_PAGES = 2_000
PDF_MAX_CHARS = 1_500_000

MSG_NO_TEXT_LAYER = (
    "This PDF has no text layer. It looks like a scan. "
    "Upload a text file instead."
)
MSG_PDF_UNREADABLE = (
    "Could not read that PDF. If it is a scan, upload a text file instead."
)

_DROP_BLOCKS = re.compile(
    r"(?is)<(script|style|nav|noscript|template|header|footer)\b[^>]*>.*?</\1>"
)
_TAGS = re.compile(r"(?is)<[^>]+>")

# GovInfo prints a margin line number at the end of each body line. It is
# either " Act 4" or glued to a hyphenated wrap, "Se-11". The number is one
# or two digits and the sequence on a page runs 1, 2, 3, … A year, an amount,
# or a section number is not that sequence.
_LINE_NO = re.compile(
    r"^(?P<body>.*\S)(?P<gap>[ \t]*-[ \t]*|[ \t]+)(?P<num>\d{1,2})[ \t]*$"
)
_VERDATE = re.compile(r"^\s*VerDate\s+\S+.*\bSfmt\b")
_GPO_BILL = re.compile(r"^\s*[•·*]?\s*HR\s+\d+\s+IH\s*$", re.IGNORECASE)
_INNST_HEADER = re.compile(
    r"^\s*\d{0,3}\s*Innst\.\s+\d+\s+L(?:\s*[–—\-].*)?\s*$"
)
_PAGE_NUMBER = re.compile(r"^\s*\d{1,3}\s*$")
# The hyphen ends the line. Spaces may sit before it ("saksbe -\n"), and a
# page break may insert a blank line. A space after the hyphen ("gebyr- \nog")
# is a real compound hyphen, not a wrap, and is left in place.
_HYPHEN_WRAP = re.compile(r"([^\n])[ \t]*-\n+[ \t]*([^\n])")
_SLASH_WRAP = re.compile(r"/[ \t]*\n+[ \t]*(?=[0-9A-Za-zÆØÅæøå])")
_PUNCT_TRIM = ".,;:!?«»\"'“”„‘’()[]–-"


def extract_text(source: str | bytes, source_type: str) -> str:
    """
    Extract plain text from a bill source.

    Args:
        source: The bill source — str for text/url, bytes for pdf.
        source_type: One of "text", "url", "pdf".

    Returns:
        Extracted plain text.

    Raises:
        ValueError: If extraction fails or source_type is unknown.
    """
    if source_type == "text":
        return source if isinstance(source, str) else source.decode("utf-8", errors="replace")

    if source_type == "url":
        if not isinstance(source, str):
            raise BillSourceError(MSG_UNSUPPORTED, 400)
        return _extract_from_url(source)

    if source_type == "pdf":
        content = source if isinstance(source, bytes) else source.encode("latin-1")
        return _extract_from_pdf(content)

    raise ValueError(f"Unknown source_type: {source_type!r}. Expected 'text', 'url', or 'pdf'.")


def _extract_from_url(url: str) -> str:
    """Fetch an official URL and return readable text. HTML is not returned raw."""
    document = fetch_official_document(url)
    if document.kind == "pdf":
        return _extract_from_pdf(document.body)
    if document.kind == "html":
        return _extract_from_html(document.body.decode("utf-8-sig", errors="replace"))
    if document.kind == "text":
        return document.body.decode("utf-8-sig", errors="replace")
    raise BillSourceError(MSG_TYPE, 400)


def _extract_from_html(html: str) -> str:
    """Strip scripts, styles, and navigation and return readable text."""
    try:
        text = _html_with_beautifulsoup(html)
    except ImportError:
        text = _html_fallback(html)
    except Exception:
        text = _html_fallback(html)
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def _html_with_beautifulsoup(html: str) -> str:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer", "noscript", "template"]):
        tag.decompose()
    return soup.get_text(separator="\n")


def _html_fallback(html: str) -> str:
    text = _DROP_BLOCKS.sub(" ", html)
    text = _TAGS.sub(" ", text)
    text = re.sub(r"&[a-z]+;", " ", text)
    return text


def _is_letter(char: str) -> bool:
    return bool(char) and unicodedata.category(char).startswith("L")


def strip_govinfo_line_numbers(page: str) -> str:
    """Drop a GovInfo margin sequence (1, 2, 3, …) from one page.

    A trailing 1–2 digit number is removed only when it continues that
    sequence. ``Act 4`` loses the ``4``. ``Se-11`` loses the ``11`` and keeps
    the hyphen so a later wrap join can rebuild ``Security``. ``2026``,
    ``1101``, and a number that is not the next line number stay.
    """
    lines = page.splitlines()
    parsed: list[tuple[str, bool, int] | None] = []
    for line in lines:
        match = _LINE_NO.match(line)
        if match is None:
            parsed.append(None)
            continue
        body = match.group("body")
        hyphen = "-" in match.group("gap")
        if hyphen and not _is_letter(body[-1]):
            parsed.append(None)
            continue
        parsed.append((body, hyphen, int(match.group("num"))))

    strip_at: set[int] = set()
    index = 0
    while index < len(lines):
        if parsed[index] is None or parsed[index][2] != 1:
            index += 1
            continue
        expected = 1
        seq: list[int] = []
        cursor = index
        while cursor < len(lines) and expected <= 99:
            item = parsed[cursor]
            if item is not None and item[2] == expected:
                if seq and cursor - seq[-1] > 2:
                    break
                seq.append(cursor)
                expected += 1
                cursor += 1
                continue
            if item is not None:
                break
            cursor += 1
        if len(seq) >= 3:
            strip_at.update(seq)
            index = max(cursor, index + 1)
            continue
        index += 1

    if not strip_at:
        return page
    out: list[str] = []
    for line_index, line in enumerate(lines):
        if line_index not in strip_at:
            out.append(line)
            continue
        body, hyphen, _num = parsed[line_index]
        out.append(body + ("-" if hyphen else ""))
    return "\n".join(out)


def _header_key(line: str) -> str:
    return re.sub(r"^\d{1,3}", "", line.strip()).strip()


def _known_running_line(line: str) -> bool:
    """A GovInfo footer, a bill-id header, or a Stortinget page header."""
    return bool(
        _VERDATE.match(line) or _GPO_BILL.match(line) or _INNST_HEADER.match(line)
    )


def strip_running_headers(pages: list[str]) -> list[str]:
    """Drop repeated page chrome and known running headers.

    A short line in the first or last few lines of a page is chrome when the
    same text, ignoring a glued page number, shows up on another page.
    ``5Innst. 29 L – 2026–2027``, ``VerDate … Sfmt``, and ``•HR 10943 IH``
    are dropped even on a single page. Body lines are left alone.
    """
    parsed = [page.splitlines() for page in pages]
    counts: dict[str, int] = {}
    for lines in parsed:
        nonempty = [i for i, line in enumerate(lines) if line.strip()]
        edge = set(nonempty[:4] + nonempty[-4:])
        seen: set[str] = set()
        for index in edge:
            key = _header_key(lines[index])
            if key and len(key) <= 120:
                seen.add(key)
        for key in seen:
            counts[key] = counts.get(key, 0) + 1
    repeated = {key for key, count in counts.items() if count >= 2 and len(pages) >= 2}

    cleaned: list[str] = []
    for lines in parsed:
        nonempty = [i for i, line in enumerate(lines) if line.strip()]
        edge = set(nonempty[:4] + nonempty[-4:])
        kept: list[str] = []
        for index, line in enumerate(lines):
            if _known_running_line(line):
                continue
            key = _header_key(line)
            if index in edge and key in repeated:
                continue
            if (
                index in edge
                and _PAGE_NUMBER.match(line)
                and any(_known_running_line(lines[other]) or _header_key(lines[other]) in repeated for other in edge)
            ):
                continue
            kept.append(line)
        cleaned.append("\n".join(kept))
    return cleaned


def collapse_letter_spacing(text: str) -> str:
    """Join a letter-spaced run. ``Ko m i t e e n`` becomes ``Komiteen``.

    A run is at least four tokens of one or two letters separated by single
    spaces. A wider gap is a word boundary, so ``v e d t  l o v e`` becomes
    ``vedt love``. A normal sentence, whose words are longer than two
    letters, is unchanged.
    """

    def collapse_piece(piece: str) -> str:
        if " " not in piece:
            return piece
        tokens = piece.split(" ")
        if len(tokens) < 4:
            return piece
        letters = 0
        for token in tokens:
            core = token.strip(_PUNCT_TRIM)
            if core == "":
                continue
            if len(core) <= 2 and all(_is_letter(char) for char in core):
                letters += 1
                continue
            return piece
        if letters < 4:
            return piece
        return "".join(tokens)

    def collapse_line(line: str) -> str:
        parts = re.split(r"( {2,})", line)
        out: list[str] = []
        for part in parts:
            if part.startswith("  "):
                out.append(" ")
            else:
                out.append(collapse_piece(part))
        return "".join(out)

    return "\n".join(collapse_line(line) for line in text.split("\n"))


def join_hyphen_wraps(text: str) -> str:
    """Join a hyphen that ends a line when the next line continues a word.

    ``Se-\\ncurity``, ``inn-\\nbetaling``, ``måne-\\nder``, and a gap such as
    ``saksbe -\\nhandling`` all join. The character before the hyphen and the
    first character of the next line have to be letters, and the continuation
    has to be lowercase, so ``2024-\\n25`` and ``End-\\nHelse`` stay split.
    """

    def repl(match: re.Match[str]) -> str:
        left, right = match.group(1), match.group(2)
        if _is_letter(left) and _is_letter(right) and right.islower():
            return left + right
        return match.group(0)

    previous = None
    while previous != text:
        previous = text
        text = _HYPHEN_WRAP.sub(repl, text)
    return text


def join_slash_wraps(text: str) -> str:
    """Join ``2019/\\n904/EU``. A slash before a new sentence is left alone."""
    return _SLASH_WRAP.sub("/", text)


def normalize_pdf_pages(pages: list[str]) -> str:
    """Clean one extracted PDF before it is shown to the model or grounded.

    Line numbers are removed per page, then running headers, then letter
    spacing, hyphen wraps, and slash wraps. The same text is what grounding
    searches. Quote characters and ordinary whitespace are folded later, on
    both the quote and this text.
    """
    pages = [strip_govinfo_line_numbers(page) for page in pages]
    pages = strip_running_headers(pages)
    text = "\n\n".join(page.strip() for page in pages if page.strip())
    text = collapse_letter_spacing(text)
    text = join_hyphen_wraps(text)
    text = join_slash_wraps(text)
    return text.strip()


def _extract_from_pdf(content: bytes) -> str:
    """Extract text from PDF bytes, capped by page and character count.

    An empty or very short result is the scanned-PDF case: the file has no
    usable text layer, so the caller is asked for a text upload. Each page
    is normalized before the pages are joined: GovInfo margin line numbers,
    repeated running headers, letter-spaced words, and hyphen or slash wraps.
    """
    try:
        import pypdf
    except ImportError as e:
        raise ImportError("pypdf is required for PDF extraction: pip install pypdf") from e

    try:
        reader = pypdf.PdfReader(io.BytesIO(content))
        page_count = len(reader.pages)
        pieces: list[str] = []
        total = 0
        for index in range(min(page_count, PDF_MAX_PAGES)):
            if total >= PDF_MAX_CHARS:
                break
            extracted = reader.pages[index].extract_text() or ""
            piece = extracted.strip()
            if not piece:
                continue
            room = PDF_MAX_CHARS - total
            if len(piece) > room:
                piece = piece[:room]
            pieces.append(piece)
            total += len(piece)
    except BillSourceError:
        raise
    except Exception as exc:
        raise BillSourceError(MSG_PDF_UNREADABLE, 400) from exc

    text = normalize_pdf_pages(pieces)
    if len(text) < MIN_BILL_CHARS:
        raise BillSourceError(MSG_NO_TEXT_LAYER, 400)
    return text
