"""
Focused checks for quotes the grounding pass was marking ungrounded.

No network and no model call. A scripted provider stands in for analysis.
Invented quotes stay ungrounded.
"""

from __future__ import annotations

import json
from typing import Any

from backend import grounding, llm, summarizer


class FakeProvider(llm.LLMProvider):
    provider_id = "fake"

    def __init__(self, responses: list[Any]):
        self.model = "fake-model"
        self.calls: list[dict[str, Any]] = []
        self._responses = list(responses)

    def complete(
        self,
        *,
        user: str,
        system: str | None = None,
        max_tokens: int = 8000,
    ) -> str:
        self.calls.append({"user": user, "system": system, "max_tokens": max_tokens})
        if not self._responses:
            raise AssertionError("FakeProvider ran out of scripted responses")
        item = self._responses.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


SHORT_TITLE = (
    "This Act may be cited as the Subsidy Disclosure Act of 2026. "
    "Congress finds that publishing the recipients of federal subsidies informs the public."
)
TOC_INTRO = "The table of contents for this Act is as follows for each title."
DEFINITIONS = (
    "In this Act, the term recipient means a person who receives a subsidy from the Secretary "
    "of the department named in this section, including a successor in interest."
)
DISCLOSURE = "The Secretary shall publish subsidy recipients in the annual report."
REPORTS = "The Secretary shall report subsidy totals to Congress every fiscal year."


def _toc_bill() -> str:
    contents = "\n".join(
        [
            "Sec. 1. Short title.",
            "Sec. 2. Table of contents.",
            "Sec. 3. Definitions.",
            "Sec. 101. Grants for rural broadband infrastructure",
            "    deployment and upkeep.",
            "Sec. 102. Reports.",
            "Sec. 103. Funding.",
        ]
    )
    return (
        "SECTION 1. SHORT TITLE.\n\n"
        + SHORT_TITLE
        + "\n\n"
        "SEC. 2. TABLE OF CONTENTS.\n\n"
        + TOC_INTRO
        + "\n\n"
        + contents
        + "\n\n"
        "SEC. 3. DEFINITIONS.\n\n"
        + DEFINITIONS
        + "\n\n"
        "SEC. 101. DISCLOSURE.\n\n"
        + DISCLOSURE
        + "\n\n"
        "SEC. 102. REPORTS.\n\n"
        + REPORTS
        + "\n"
    )


def _payload(quote: str, section_id: str = "Sec. 101", **overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "title": "Subsidy Disclosure Act",
        "title_quote": quote,
        "plain_summary": "Publishes subsidy recipients.",
        "plain_summary_quote": quote,
        "sections": [
            {
                "section_id": section_id,
                "heading": "Disclosure",
                "summary": "Publishes recipients.",
                "significance": "high",
                "significance_reason": "Operative rule.",
                "quote": quote,
            }
        ],
        "beneficiaries": {
            "benefits": [{"claim": "the public", "quote": quote}],
            "costs": [],
            "regulated": [],
        },
        "red_flags": [],
        "comparable_laws": [],
        "open_questions": [],
        "metadata": {"complexity": "low"},
    }
    data.update(overrides)
    return data


def _cite(quote: str, source: str, section: str) -> dict[str, Any]:
    return grounding.accept_quote(
        quote,
        source,
        cited_section=section,
        spans=grounding.bill_section_spans(source),
    )


def test_toc_duplicate_uses_the_body_heading():
    bill = _toc_bill()
    assert len(SHORT_TITLE) > grounding._TOC_MAX_GAP
    assert len(TOC_INTRO) <= grounding._TOC_MAX_GAP
    assert grounding.quote_meets_minimum(TOC_INTRO)
    assert grounding.quote_meets_minimum(DISCLOSURE)
    spans = grounding.bill_section_spans(bill)
    contents = [span for span in spans if span["in_toc"]]
    assert len(contents) >= grounding._TOC_MIN_RUN
    assert any(span["key"] == (("sec", "101"),) and not span["in_toc"] for span in spans)
    assert any(span["key"] == (("sec", "101"),) and span["in_toc"] for span in spans)

    disclosure = _cite(DISCLOSURE, bill, "Sec. 101")
    assert disclosure["grounded"] is True, disclosure["grounding_reason"]
    assert disclosure["quote_start"] == bill.find(DISCLOSURE)
    assert disclosure["quote_start"] > bill.find("SEC. 101. DISCLOSURE.")

    # The short title is outside the contents run. Its contents line is not the section.
    title = _cite(SHORT_TITLE, bill, "Sec. 1")
    assert title["grounded"] is True, title["grounding_reason"]
    assert title["quote_start"] == bill.find(SHORT_TITLE)
    assert title["quote_start"] < bill.find("Sec. 1. Short title.")

    # The contents section's own heading is inside the run. Prefer the prose under it.
    intro = _cite(TOC_INTRO, bill, "Sec. 2")
    assert intro["grounded"] is True, intro["grounding_reason"]
    assert bill.find("SEC. 2. TABLE OF CONTENTS.") < intro["quote_start"] < bill.find("Sec. 1. Short title.")


def test_two_body_headings_with_the_same_number_stay_ambiguous():
    first = "The Secretary shall publish subsidy recipients in the annual report to Congress."
    second = "The Secretary shall publish subsidy recipients in the annual report to Congress."
    other = "The Secretary shall report subsidy totals to Congress every fiscal year in writing."
    bill = (
        "SEC. 101. Disclosure.\n\n"
        + first
        + "\n\n"
        "SEC. 102. Reports.\n\n"
        + other
        + "\n\n"
        "SEC. 101. Again.\n\n"
        + second
        + "\n"
    )
    spans = grounding.bill_section_spans(bill)
    assert not any(span["in_toc"] for span in spans)
    located = _cite(first, bill, "Sec. 101")
    assert located["grounded"] is False
    assert located["grounding_reason"] == "section_ambiguous"


def test_toc_does_not_ground_a_quote_from_another_section():
    bill = _toc_bill()
    missed = _cite(REPORTS, bill, "Sec. 101")
    assert missed["grounded"] is False
    assert missed["grounding_reason"] == "quote_not_in_section"
    # A contents line is not a quote of the section it names.
    heading = "Sec. 101. Grants for rural broadband infrastructure"
    assert _cite(heading + " deployment and upkeep.", bill, "Sec. 101")["grounded"] is False


def test_typography_folds_quotes_dashes_spaces_and_line_breaks():
    curly = (
        "The \u201cSecretary\u201d shall publish subsidy recipients \u2014 every year, "
        "and shall post the list."
    )
    straight = (
        'The "Secretary" shall publish subsidy recipients - every year, '
        "and shall post the list."
    )
    assert grounding.quote_meets_minimum(straight)
    located = grounding.accept_quote(straight, curly)
    assert located["grounded"] is True
    assert curly[located["quote_start"] : located["quote_end"]] == curly

    spaced = "The\u00a0Secretary   shall\n\npublish subsidy recipients in this annual report."
    plain = "The Secretary shall publish subsidy recipients in this annual report."
    collapsed = grounding.accept_quote(plain, spaced)
    assert collapsed["grounded"] is True
    span = spaced[collapsed["quote_start"] : collapsed["quote_end"]]
    assert "\u00a0" in span and "\n" in span

    hyphenated = "minister właściwy do spraw rozwoju regional-\nnego publikuje wykaz odbiorców dotacji"
    joined = "minister właściwy do spraw rozwoju regionalnego publikuje wykaz odbiorców dotacji"
    assert grounding.accept_quote(joined, hyphenated)["grounded"] is True
    # A different word, and a syllable split the rule refuses, stay ungrounded.
    changed = joined.replace("regionalnego", "krajowego")
    assert grounding.accept_quote(changed, hyphenated)["grounded"] is False
    assert grounding.accept_quote(
        "catdog walks into the statute and stays there today.",
        "cat-\ndog walks into the statute and stays there today.",
    )["grounded"] is False


def test_nfkc_fullwidth_matches_and_oe_does_not():
    fullwidth = "The Secretary shall publish subsidy recipients in this \uff21nnual report."
    plain = "The Secretary shall publish subsidy recipients in this Annual report."
    assert grounding.fold_for_match(fullwidth)[0] == grounding.fold_for_match(plain)[0]
    assert grounding.accept_quote(plain, fullwidth)["grounded"] is True

    # A non-breaking hyphen is a hyphen for matching, not a deleted character.
    broken = "The Secretary shall publish subsidy\u2011recipients in this annual report."
    assert grounding.accept_quote(
        "The Secretary shall publish subsidy-recipients in this annual report.",
        broken,
    )["grounded"] is True

    french = "The cœur of this act shall publish subsidy recipients each year."
    assert grounding.fold_for_match(french)[0] == french
    assert grounding.accept_quote(french.replace("\u0153", "oe"), french)["grounded"] is False


def test_govinfo_backtick_quotes_match_straight_and_curly_quotes():
    source = (
        "This Act may be cited as the ``Subsidy Disclosure Act'' "
        "for every recipient on the published list."
    )
    straight = (
        'This Act may be cited as the "Subsidy Disclosure Act" '
        "for every recipient on the published list."
    )
    curly = (
        "This Act may be cited as the \u201cSubsidy Disclosure Act\u201d "
        "for every recipient on the published list."
    )
    assert grounding.quote_meets_minimum(straight)
    for quote in (straight, curly):
        located = grounding.accept_quote(quote, source)
        assert located["grounded"] is True, quote
        assert "``" in source[located["quote_start"] : located["quote_end"]]
    assert grounding.accept_quote(straight.replace("Disclosure", "Secrecy"), source)["grounded"] is False


def test_ellipsis_gap_grounds_fragments_in_order():
    source = (
        "The Secretary shall publish, on a website available to the public, "
        "the names of subsidy recipients each calendar year."
    )
    quote = "The Secretary shall publish ... the names of subsidy recipients each calendar year."
    assert grounding.quote_meets_minimum(quote)
    located = grounding.accept_quote(quote, source)
    assert located["grounded"] is True
    assert located["grounding_reason"] == "ellipsis"
    assert located["quote_start"] == source.find("The Secretary shall publish")
    assert source[located["quote_end"] - 1 : located["quote_end"]] == "."

    dots = quote.replace("...", "\u2026")
    unicode_hit = grounding.accept_quote(dots, source)
    assert unicode_hit["grounded"] is True
    assert unicode_hit["grounding_reason"] == "ellipsis"


def test_ellipsis_rejects_tiny_fragments_inventions_and_reordering():
    source = (
        "The Secretary shall publish, on a website available to the public, "
        "the names of subsidy recipients each calendar year."
    )
    tiny = "Secretary ... publish ... subsidy ... recipients each calendar year."
    assert grounding.quote_meets_minimum(tiny)
    refused = grounding.accept_quote(tiny, source)
    assert refused["grounded"] is False
    assert refused["grounding_reason"] == "quote_not_in_source"

    invented = (
        "The Secretary shall publish ... a secret slush fund for favored contractors only."
    )
    assert grounding.accept_quote(invented, source)["grounded"] is False

    reversed_quote = (
        "the names of subsidy recipients each calendar year ... The Secretary shall publish"
    )
    assert grounding.accept_quote(reversed_quote, source)["grounded"] is False


def test_ellipsis_gap_cannot_span_distant_sentences():
    first = "The Secretary shall publish subsidy recipients in this annual report."
    second = "The Comptroller shall audit every grant recipient in this annual report."
    gap = " unrelated padding" * 80
    assert len(gap) > grounding.MAX_ELLIPSIS_GAP
    source = first + gap + second
    quote = first[: first.find(" in this")] + " ... " + second
    assert grounding.quote_meets_minimum(quote)
    located = grounding.accept_quote(quote, source)
    assert located["grounded"] is False
    assert located["grounding_reason"] == "quote_not_in_source"
    # The same fragments with a short gap still ground.
    close = grounding.accept_quote(quote, first + " " + second)
    assert close["grounded"] is True
    assert close["grounding_reason"] == "ellipsis"


def test_title_and_summary_use_the_same_normalization():
    sentence = (
        "This Act may be cited as the \u201cSubsidy Disclosure Act\u201d \u2014 "
        "and the Secretary shall publish subsidy\u00a0recipients."
    )
    quote = (
        'This Act may be cited as the "Subsidy Disclosure Act" - '
        "and the Secretary shall publish subsidy recipients."
    )
    bill = f"SEC. 101. Title.\n\n{sentence}\n"
    body = _payload(quote)
    result = summarizer.analyze_bill(bill, provider=FakeProvider([json.dumps(body)]))
    assert result.sections[0]["grounded"] is True
    assert result.plain_summary_grounded is True
    assert result.plain_summary_grounding_reason == "exact"
    assert result.title_grounded is True
    assert result.title_grounding_reason == "exact"
    assert result.beneficiary_claims[0]["grounded"] is True

    gapped = (
        'This Act may be cited as the "Subsidy Disclosure Act" ... '
        "and the Secretary shall publish subsidy recipients."
    )
    gapped_body = _payload(gapped)
    gapped_result = summarizer.analyze_bill(bill, provider=FakeProvider([json.dumps(gapped_body)]))
    assert gapped_result.sections[0]["grounding_reason"] == "ellipsis"
    assert gapped_result.plain_summary_grounded is True
    assert gapped_result.plain_summary_grounding_reason == "ellipsis"
    assert gapped_result.title_grounded is True
    assert gapped_result.title_grounding_reason == "ellipsis"

    invented = _payload(quote.replace("Disclosure", "Secrecy"))
    missed = summarizer.analyze_bill(bill, provider=FakeProvider([json.dumps(invented)]))
    assert missed.sections[0]["grounded"] is False
    assert missed.plain_summary_grounded is False
    assert missed.title_grounded is False


def test_truncation_prefix_at_the_excerpt_boundary_is_grounded(monkeypatch):
    sentence = (
        "This Act may be cited as the Subsidy Disclosure Act and the Secretary "
        "shall publish subsidy recipients in the annual report."
    )
    prefix = "SEC. 101. Disclosure.\n\n"
    tail = "\n\n" + ("The omitted rider awards a private contractor an exclusive subsidy. " * 8)
    bill = prefix + sentence + tail
    cut_at = sentence.index(" and the Secretary")
    assert grounding.quote_meets_minimum(sentence[:cut_at])
    cut = len(prefix) + cut_at
    assert cut < len(bill)
    monkeypatch.setattr(summarizer, "MAX_SINGLE_PASS_CHARS", cut)

    body = _payload(sentence)
    result = summarizer.analyze_bill(bill, provider=FakeProvider([json.dumps(body)]))
    assert result.truncation["truncated"] is True
    assert result.sections[0]["grounded"] is True
    assert result.sections[0]["grounding_reason"] == "truncation_prefix"
    assert result.sections[0]["quote_start"] == bill.find(sentence)
    assert result.sections[0]["quote_end"] == bill.find(sentence) + len(sentence)
    assert result.plain_summary_grounded is True
    assert result.plain_summary_grounding_reason == "truncation_prefix"
    assert result.title_grounded is True
    assert result.title_grounding_reason == "truncation_prefix"
    assert result.beneficiary_claims[0]["grounded"] is True


def test_invented_continuation_and_tail_only_quotes_stay_ungrounded():
    sentence = (
        "This Act may be cited as the Subsidy Disclosure Act and the Secretary "
        "shall publish subsidy recipients in the annual report."
    )
    prefix = "SEC. 101. Disclosure.\n\n"
    tail_sentence = "The omitted rider awards a private contractor an exclusive subsidy later on."
    bill = prefix + sentence + "\n\n" + tail_sentence + "\n"
    cut_at = sentence.index(" and the Secretary")
    cut = len(prefix) + cut_at
    spans = grounding.bill_section_spans(bill)
    covered = [(0, cut)]

    invented = sentence[:cut_at] + " and then secretly cancel every reporting duty forever."
    assert invented not in bill
    assert grounding.quote_meets_minimum(invented)
    refused = grounding.accept_quote(
        invented, bill, covered=covered, cited_section="Sec. 101", spans=spans
    )
    assert refused["grounded"] is False
    assert refused["grounding_reason"] == "quote_not_in_source"

    # Fifteen characters of the real sentence sit in the excerpt. The full
    # sentence is in the fetched bill, but the model saw only those fifteen
    # characters, so in this track it is not grounded; the reason says it sits
    # outside the analyzed part.
    start = bill.find(sentence)
    assert not grounding.quote_meets_minimum(bill[start : start + 15])
    overlap = grounding.accept_quote(
        sentence, bill, covered=[(0, start + 15)], cited_section="Sec. 101", spans=spans
    )
    assert overlap["grounded"] is False
    assert overlap["grounding_reason"] == "outside_analyzed_part"

    tail_only = grounding.accept_quote(
        tail_sentence, bill, covered=covered, cited_section="Sec. 101", spans=spans
    )
    assert tail_sentence not in bill[:cut]
    assert tail_only["grounded"] is False
    assert tail_only["grounding_reason"] == "outside_analyzed_part"
