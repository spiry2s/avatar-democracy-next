"""Bill language, chosen locally.

No model call. A known official host decides first. Pasted text and uploads
fall back to diacritics and a few everyday words. The result is ``en``,
``pl``, or ``nb`` (Norwegian Bokmål, shown in the UI as NO).
"""

from __future__ import annotations

import re
from contextvars import ContextVar, Token
from urllib.parse import urlsplit

from backend.bill_fetch import OFFICIAL_BILL_HOSTS

LANG_EN = "en"
LANG_PL = "pl"
LANG_NB = "nb"
LANGS = (LANG_EN, LANG_PL, LANG_NB)

# The analyze route sets this for the one model call. A test that replaces
# analyze_for_api still receives only the bill text.
_BILL_LANGUAGE: ContextVar[str] = ContextVar("bill_language", default=LANG_EN)

# Hosts the fetcher actually allows, plus regjeringen.no, which is a
# Norwegian government host the UI names even though it is not fetched.
_PL_SUFFIXES = (
    "sejm.gov.pl",
    "senat.gov.pl",
)
_NB_SUFFIXES = (
    "stortinget.no",
    "lovdata.no",
    "regjeringen.no",
)
_EN_SUFFIXES = (
    "congress.gov",
    "govinfo.gov",
)

# ó counts for Polish, as requested. æ ø å count for Norwegian.
_PL_MARKS = "ąęłśżźćńó"
_NB_MARKS = "æøå"

# Distinctive words, not the short ones shared with English.
_PL_WORDS = frozenset({
    "ustawa",
    "ustawy",
    "ustawie",
    "sejmu",
    "sejm",
    "senatu",
    "senat",
    "artykuł",
    "artykul",
    "rozdział",
    "rozdzial",
    "przepis",
    "przepisy",
    "stanowi",
    "postanawia",
    "rzeczpospolitej",
    "druk",
    "oraz",
    "który",
    "ktory",
    "która",
    "ktora",
})
_NB_WORDS = frozenset({
    "stortinget",
    "lovforslag",
    "proposisjon",
    "kongeriket",
    "norge",
    "departementet",
    "regjeringen",
    "paragraf",
    "vedtas",
    "loven",
    "ikke",
    "skal",
    "denne",
    "etter",
    "mellom",
    "også",
    "ogsa",
})

_WORD = re.compile(r"[0-9A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźżÆØÅæøå]+", re.UNICODE)

# Public landing copy. The English page stays the file on disk. These
# replace that copy when the visitor picked Polish or Norwegian.
_LANDING_PL = {
    "Skip to content": "Przejdź do treści",
    "Language": "Język",
    "This demo is closed": "To demo jest zamknięte",
    "Bringing direct democracy into the 21st century": "Demokracja bezpośrednia na miarę XXI wieku",
    "Citizens configure an Avatar, review what it reads, and override it.": (
        "Ustawiasz awatara, sprawdzasz, co czyta, i możesz to zmienić."
    ),
    "An invitation is required.": "Potrzebne jest zaproszenie.",
    "Continue to the demo": "Przejdź do demo",
    "Abstract network of citizens linked to one Avatar": (
        "Abstrakcyjna sieć ludzi połączonych z jednym awatarem"
    ),
}
_LANDING_NB = {
    "Skip to content": "Hopp til innhold",
    "Language": "Språk",
    "This demo is closed": "Denne demoen er stengt",
    "Bringing direct democracy into the 21st century": "Direkte demokrati for det 21. århundret",
    "Citizens configure an Avatar, review what it reads, and override it.": (
        "Du setter opp en avatar, ser hva den leser, og kan overstyre den."
    ),
    "An invitation is required.": "Du trenger en invitasjon.",
    "Continue to the demo": "Gå videre til demoen",
    "Abstract network of citizens linked to one Avatar": (
        "Abstrakt nettverk av innbyggere koblet til én avatar"
    ),
}


def push_language(value: str | None) -> Token[str]:
    return _BILL_LANGUAGE.set(normalize_lang(value))


def reset_language(token: Token[str]) -> None:
    _BILL_LANGUAGE.reset(token)


def current_language() -> str:
    return _BILL_LANGUAGE.get()


def normalize_lang(value: str | None) -> str:
    """``en``, ``pl``, or ``nb``. Anything else, including ``no``, is English."""
    text = (value or "").strip().lower()
    if text == "no":
        return LANG_NB
    if text in {LANG_EN, LANG_PL, LANG_NB}:
        return text
    return LANG_EN


def _host(url: str) -> str:
    raw = url.strip()
    if not raw:
        return ""
    if "://" not in raw:
        raw = "https://" + raw
    host = urlsplit(raw).hostname or ""
    return host.lower().rstrip(".")


def _under(host: str, suffixes: tuple[str, ...]) -> bool:
    for suffix in suffixes:
        if host == suffix or host.endswith("." + suffix):
            return True
    return False


def language_for_host(host: str) -> str | None:
    """Language for an official bill host, or None when the host is unknown.

    Matching uses the same names as ``OFFICIAL_BILL_HOSTS``. ``regjeringen.no``
    is included because it is a Norwegian government publisher, even though
    the fetcher does not download it.
    """
    name = (host or "").strip().lower().rstrip(".")
    if not name:
        return None
    # Only the fetcher's allowlist, plus regjeringen.no. A look-alike host
    # such as evil.sejm.gov.pl does not count.
    allowed = name in OFFICIAL_BILL_HOSTS or name == "regjeringen.no" or name.endswith(".regjeringen.no")
    if not allowed:
        return None
    if _under(name, _PL_SUFFIXES):
        return LANG_PL
    if _under(name, _NB_SUFFIXES):
        return LANG_NB
    if _under(name, _EN_SUFFIXES):
        return LANG_EN
    return None


def _word_hits(text: str, words: frozenset[str]) -> int:
    count = 0
    for match in _WORD.finditer(text):
        if match.group(0).lower() in words:
            count += 1
    return count


def detect_text_language(text: str | None) -> str:
    """Stopwords and diacritics. Empty text is English."""
    raw = text or ""
    if not raw.strip():
        return LANG_EN
    lowered = raw.lower()
    pl_marks = sum(lowered.count(ch) for ch in _PL_MARKS)
    nb_marks = sum(lowered.count(ch) for ch in _NB_MARKS)
    pl_words = _word_hits(lowered, _PL_WORDS)
    nb_words = _word_hits(lowered, _NB_WORDS)
    pl_score = pl_marks * 3 + pl_words * 2
    nb_score = nb_marks * 3 + nb_words * 2
    # Unambiguous Polish letters, or ó, win unless Norwegian letters are stronger.
    if pl_marks and pl_score >= nb_score:
        return LANG_PL
    if nb_marks and nb_score > pl_score:
        return LANG_NB
    if pl_words >= 2 and pl_score >= nb_score:
        return LANG_PL
    if (nb_marks or nb_words >= 2) and nb_score > pl_score:
        return LANG_NB
    if pl_marks:
        return LANG_PL
    return LANG_EN


def detect_language(text: str | None = None, url: str | None = None) -> str:
    """Host first, then the text. Always one of en, pl, nb."""
    if url:
        found = language_for_host(_host(url))
        if found:
            return found
    return detect_text_language(text)


def output_language_name(language: str) -> str:
    """Name used in the analysis prompt. The schema itself stays English."""
    return {
        LANG_EN: "English",
        LANG_PL: "Polish",
        LANG_NB: "Norwegian Bokmål",
    }[normalize_lang(language)]


def translate_landing(html: str, language: str) -> str:
    """Public landing HTML in Polish or Norwegian. English comes back unchanged."""
    lang = normalize_lang(language)
    if lang == LANG_EN:
        return html
    table = _LANDING_PL if lang == LANG_PL else _LANDING_NB
    html_lang = "pl" if lang == LANG_PL else "nb"
    body = html.replace('<html lang="en">', f'<html lang="{html_lang}">', 1)
    body = body.replace(' aria-current="page"', "", 1)
    needle = f'hreflang="{html_lang}"'
    body = body.replace(needle, needle + ' aria-current="page"', 1)
    label = table.get("Language")
    if label:
        body = body.replace('aria-label="Language"', f'aria-label="{label}"', 1)
    for english, translated in table.items():
        if english == "Language":
            continue
        # Replace every copy, including Open Graph and Twitter tags in <head>.
        body = body.replace(english, translated)
    if lang == LANG_PL:
        body = body.replace("/landing/og-en.png", "/landing/og-pl.png")
        body = body.replace('property="og:locale" content="en_US"', 'property="og:locale" content="pl_PL"', 1)
    else:
        body = body.replace("/landing/og-en.png", "/landing/og-nb.png")
        body = body.replace('property="og:locale" content="en_US"', 'property="og:locale" content="nb_NO"', 1)
    return body
