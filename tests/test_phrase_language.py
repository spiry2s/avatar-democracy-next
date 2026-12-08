"""Polish and Norwegian short quotes, and names that are not in the bill.

No network and no model call. The phrases are the ones a round-3 review
showed could ground any claim once the English function-word list was the
only list.
"""

from __future__ import annotations

from backend import grounding

_PL = (
    "Ustawa z dnia 14 marca 2024 r.\n"
    "Art. 1.\n"
    "Przepisy art. 44 stosuje się odpowiednio.\n"
    "W art. 45 wprowadza się zmianę.\n"
    "Art. 2.\n"
    "Ustawa wchodzi w życie po upływie 6 miesięcy od dnia ogłoszenia.\n"
)

_NO = (
    "I\n"
    "I lov 9. mars 1973 nr. 14 om vern mot tobakksskader gjøres følgende endringer:\n"
    "§ 38 syvende ledd oppheves.\n"
    "§ 42 nytt annet ledd skal lyde:\n"
    "Departementet kan også forby produksjon av produktkategorier som er forbudt å innføre og selge.\n"
    "III\n"
    "1. Loven trer i kraft straks. Kongen kan gi overgangsregler.\n"
    "Kongen kan gje overgangsreglar.\n"
    "Den som bryter forbudet straffes på samme måte.\n"
    "Den som bryt forbodet straffast på same måte.\n"
)

_PL_BARE = (
    "wchodzi w życie",
    "od dnia ogłoszenia",
    "stosuje się odpowiednio",
)
_NO_BARE = (
    "i kraft straks",
    "trer i kraft straks",
    "kan gi overgangsregler",
    "straffes på samme måte",
    "kan gje overgangsreglar",
    "straffast på same måte",
)


def _spans(source: str) -> list[dict]:
    return grounding.bill_section_spans(source)


def test_polish_boilerplate_does_not_ground_a_claim():
    spans = _spans(_PL)
    cited = {
        "wchodzi w życie": "Art. 2",
        "od dnia ogłoszenia": "Art. 2",
        "stosuje się odpowiednio": "Art. 1",
    }
    for phrase in _PL_BARE:
        hit = grounding.accept_quote(
            phrase, _PL, cited_section=cited[phrase], spans=spans, language="pl"
        )
        assert hit["grounded"] is False, phrase
        assert hit["grounding_reason"] == "quote_too_short"
    # The same words inside the real article still do not carry a wrong claim.
    wrong = grounding.accept_quote(
        "wchodzi w życie",
        _PL,
        cited_section="Art. 2",
        spans=spans,
        language="pl",
    )
    assert wrong["grounded"] is False
    # The full cross-reference sentence, and the one-line shape, stay grounded.
    sentence = "Przepisy art. 44 stosuje się odpowiednio."
    kept = grounding.accept_quote(sentence, _PL, cited_section="Art. 1", spans=spans, language="pl")
    assert kept["grounded"] is True
    article = "Ustawa wchodzi w życie po upływie 6 miesięcy od dnia ogłoszenia."
    whole = grounding.accept_quote(article, _PL, cited_section="Art. 2", spans=spans, language="pl")
    assert whole["grounded"] is True


def test_norwegian_boilerplate_does_not_ground_a_claim():
    spans = _spans(_NO)
    for phrase in _NO_BARE:
        hit = grounding.accept_quote(phrase, _NO, cited_section="III", spans=spans, language="nb")
        assert hit["grounded"] is False, phrase
        assert hit["grounding_reason"] == "quote_too_short"
    repeal = grounding.accept_quote(
        "§ 38 syvende ledd oppheves.",
        _NO,
        cited_section="§ 38",
        spans=spans,
        language="nb",
    )
    assert repeal["grounded"] is True
    # Nynorsk twins use the same list as bokmål.
    nynorsk = grounding.accept_quote(
        "kan gje overgangsreglar",
        _NO,
        cited_section="III",
        spans=spans,
        language="nn",
    )
    assert nynorsk["grounded"] is False


def test_unknown_language_is_the_strictest_list():
    spans = _spans(_PL)
    for language in ("", "xx", "und"):
        hit = grounding.accept_quote(
            "wchodzi w życie",
            _PL,
            cited_section="Art. 2",
            spans=spans,
            language=language,
        )
        assert hit["grounded"] is False
    # English wording is unchanged when the language is unknown: two real
    # content words still count, and a function-word phrase still does not.
    us = (
        "SEC. 1106. TIMELY AND UNIFIED FEDERAL REVIEWS.\n"
        "\n"
        "    The designation shall be final and conclusive when the Chairman acts.\n"
        "    The Secretary shall keep the record.\n"
    )
    us_spans = _spans(us)
    kept = grounding.accept_quote(
        "final and conclusive", us, cited_section="Sec. 1106", spans=us_spans, language="xx"
    )
    assert kept["grounded"] is True
    rejected = grounding.accept_quote(
        "The Secretary shall", us, cited_section="Sec. 1106", spans=us_spans, language=""
    )
    assert rejected["grounded"] is False
    assert rejected["grounding_reason"] == "quote_too_short"


def test_a_sentence_initial_article_is_not_an_organisation():
    source = "Loven gir departementet hjemmel til å fastsette satser i forskrift.\n"
    missing = grounding.names_missing_from_bill("Det presise nivået er ikke tallfestet.", source)
    assert missing == []


def test_labels_stay_rejected_in_polish_and_norwegian():
    for quote, source, cited in (
        ("Art. 2.", _PL, "Art. 2"),
        ("III", _NO, "III"),
    ):
        hit = grounding.accept_quote(quote, source, cited_section=cited, spans=_spans(source))
        assert hit["grounded"] is False
        assert hit["grounding_reason"] == "quote_too_short"


def test_mattilsynet_is_withheld_even_when_the_quote_is_in_the_bill():
    quote = (
        "Departementet kan også forby produksjon av produktkategorier "
        "som er forbudt å innføre og selge."
    )
    data = {
        "title": "Endringer i tobakksskadeloven",
        "title_quote": quote,
        "plain_summary": "Loven gir departementet hjemmel til å forby produksjon.",
        "plain_summary_quote": quote,
        "sections": [
            {
                "section_id": "§ 42",
                "heading": "Produksjonsforbud",
                "summary": "Departementet kan forby produksjon.",
                "significance": "high",
                "quote": quote,
            }
        ],
        "red_flags": [],
        "beneficiaries": {
            "benefits": [
                {
                    "claim": "Myndighetene (Helsedirektoratet og Mattilsynet) får økte ressurser.",
                    "quote": quote,
                }
            ],
            "costs": [],
            "regulated": [],
        },
        "open_questions": [
            "Vil hjemmelen bli brukt mot Den norske snusfabrikken?",
        ],
        "metadata": {},
    }
    # The committee text names the factory across a blank line. That name is
    # in the bill. Mattilsynet is not, and the attached quote still matches.
    source = _NO + "\nSMB Norge og\nMosseregionens Næringsutvikling er, i likhet med Den\n\nNorske Snusfabrikken, kritiske.\n"
    out = grounding.apply_grounding(data, source, language="nb")
    claim = out["beneficiary_claims"][0]
    assert claim["grounded"] is False
    assert claim["grounding_reason"] == "name_not_in_bill"
    assert claim["withheld_from_avatar"] is True
    assert any("Mattilsynet" in name for name in claim["names_not_in_bill"])
    assert claim["quote"] == quote
    question = out["open_question_marks"][0]
    assert question["grounded"] is True
    assert "names_not_in_bill" not in question

    bare = _NO
    marked = grounding.apply_grounding(data, bare, language="nb")
    missing = marked["open_question_marks"][0]
    assert missing["grounded"] is False
    assert missing["grounding_reason"] == "name_not_in_bill"
    assert missing["withheld_from_avatar"] is True
    assert "snusfabrikken" in missing["names_not_in_bill"][0].casefold()
    # A name on the section is marked and does not unground the quote.
    assert marked["sections"][0]["grounded"] is True
    assert out["grounding"]["high_severity_ungrounded_flags"] == 0
