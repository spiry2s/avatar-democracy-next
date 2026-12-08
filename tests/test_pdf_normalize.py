"""PDF text is cleaned before grounding, without inventing a quote.

No network and no model. Each rule is checked on a small string. A changed
word still fails after the same cleaning.
"""

from __future__ import annotations

from backend import extractors, grounding


def test_govinfo_line_numbers_follow_the_page_sequence():
    page = (
        "Be it enacted by the Senate and House of Representa-1\n"
        "tives of the United States of America in Congress assembled, 2\n"
        "SECTION 1. SHORT TITLE. 3\n"
        "This Act may be cited as the ''Counsel for Kids Act 4\n"
        "of 2026''. 5\n"
        "Homeland Se-6\n"
        "curity remains in the text. 7\n"
    )
    cleaned = extractors.strip_govinfo_line_numbers(page)
    assert "Representa-\n" in cleaned
    assert "assembled," in cleaned
    assert "Act\n" in cleaned or cleaned.splitlines()[3].endswith("Act")
    assert "of 2026''." in cleaned
    assert "Se-\n" in cleaned
    assert not any(line.rstrip()[-1:].isdigit() and line.rstrip()[-2:-1].isspace() for line in cleaned.splitlines())
    # A year and a number that is not the next line number stay.
    untouched = "The appropriation is 40\nThe next grant is 41\n"
    assert extractors.strip_govinfo_line_numbers(untouched) == untouched
    short = extractors.strip_govinfo_line_numbers("Only one numbered line 1\nThen a year 2026\n")
    assert " 1" in short
    assert "2026" in short


def test_running_headers_and_the_stortinget_page_header_are_dropped():
    pages = [
        "Innst. 29 L\nBody of the first page stays in the bill text here.\n",
        "2 Innst. 29 L – 2026–2027\nMore bill text that is not a running header at all.\n",
        "5Innst. 29 L – 2026–2027\n§ 34 d skal lyde:\n",
    ]
    cleaned = extractors.strip_running_headers(pages)
    joined = "\n".join(cleaned)
    assert "Innst. 29 L" not in joined
    assert "Body of the first page" in joined
    assert "More bill text" in joined
    assert "§ 34 d skal lyde:" in joined

    gpo = [
        "2\n•HR 10943 IH\nSEC. 2. PROVISION OF COUNSEL.\nVerDate Sep 11 2014 20:05 Oct 30, 2026 Jkt 079200 PO 00000 Frm 00002 Fmt 6652 Sfmt 6201 E:\\BILLS\\H10943.IH\n",
    ]
    text = extractors.strip_running_headers(gpo)[0]
    assert "VerDate" not in text
    assert "HR 10943" not in text
    assert "SEC. 2. PROVISION OF COUNSEL." in text


def test_hyphen_and_slash_wraps_join_and_real_hyphens_stay():
    text = "Homeland Se-\ncurity and inn-\nbetaling and seks måne-\nder and direktiv 2019/\n904/EU."
    joined = extractors.join_slash_wraps(extractors.join_hyphen_wraps(text))
    assert "Security" in joined
    assert "innbetaling" in joined
    assert "måneder" in joined
    assert "2019/904/EU" in joined

    spaced = extractors.join_hyphen_wraps("saksbe -\nhandlingstiden")
    assert spaced == "saksbehandlingstiden"
    # A blank line from a page break is still the same wrap.
    assert extractors.join_hyphen_wraps("under -\n\nsøkelser") == "undersøkelser"
    # A space after the hyphen is the compound in "gebyr- og", not a wrap.
    compound = extractors.join_hyphen_wraps("gebyr- \nog avgiftssystemet")
    assert "gebyr- \nog" in compound or "gebyr- og" in compound.replace(" \n", " ")
    assert "gebyrog" not in compound
    assert extractors.join_hyphen_wraps("12-\n500") == "12-\n500"
    assert extractors.join_hyphen_wraps("End-\nHelse") == "End-\nHelse"


def test_letter_spacing_collapses_a_run_and_leaves_a_sentence():
    spaced = "Ko m i t e e n  understreker betydningen av å hindre"
    assert extractors.collapse_letter_spacing(spaced) == "Komiteen understreker betydningen av å hindre"
    words = "v e d t  l o v e"
    assert extractors.collapse_letter_spacing(words) == "vedt love"
    sentence = "The Secretary shall publish subsidy recipients in this annual report."
    assert extractors.collapse_letter_spacing(sentence) == sentence
    # Section numbers and amounts are not letter-spaced words.
    assert extractors.collapse_letter_spacing("§ 15 annet ledd skal lyde:") == "§ 15 annet ledd skal lyde:"
    assert extractors.collapse_letter_spacing("The fee is 12 500 kroner.") == "The fee is 12 500 kroner."


def test_quote_marks_and_whitespace_fold_on_both_sides():
    source = (
        "This Act may be cited as the \u2018\u2018Subsidy Disclosure Act\u2019\u2019 "
        "for every\nrecipient on the published list."
    )
    quotes = (
        "''Subsidy Disclosure Act''",
        '"Subsidy Disclosure Act"',
        "\u201cSubsidy Disclosure Act\u201d",
        "\u201eSubsidy Disclosure Act\u201d",
        "\u2018\u2018Subsidy Disclosure Act\u2019\u2019",
    )
    for marks in quotes:
        quote = (
            f"This Act may be cited as the {marks} "
            "for every recipient on the published list."
        )
        located = grounding.accept_quote(quote, source)
        assert located["grounded"] is True, marks


def test_one_list_marker_may_be_dropped_and_a_changed_word_may_not():
    source = (
        "Bevillingshavere skal betale en årlig avgift for å dekke myndighetenes kostnader til\n"
        "a. gjennomføring av direktivet i denne loven uten unntak.\n"
    )
    dropped = (
        "Bevillingshavere skal betale en årlig avgift for å dekke myndighetenes kostnader til "
        "gjennomføring av direktivet i denne loven uten unntak."
    )
    assert grounding.accept_quote(dropped, source)["grounded"] is True
    kept = dropped.replace("til gjennomføring", "til a. gjennomføring")
    assert grounding.accept_quote(kept, source)["grounded"] is True
    changed = dropped.replace("årlig", "månedlig")
    assert grounding.accept_quote(changed, source)["grounded"] is False
    two = (
        "Bevillingshavere skal betale en årlig avgift for å dekke myndighetenes kostnader til\n"
        "a. gjennomføring av\n"
        "b. direktivet i denne loven uten unntak for noen.\n"
    )
    both_dropped = (
        "Bevillingshavere skal betale en årlig avgift for å dekke myndighetenes kostnader til "
        "gjennomføring av direktivet i denne loven uten unntak for noen."
    )
    assert grounding.accept_quote(both_dropped, two)["grounded"] is False


def test_cleaned_text_does_not_ground_a_fabricated_quote():
    pages = [
        "The Secretary shall publish subsidy recipients in this annual report. 1\n"
        "The duty is annual and it is not optional for the agency. 2\n"
        "A third line keeps the line-number sequence going here. 3\n"
    ]
    text = extractors.normalize_pdf_pages(pages)
    assert " 1" not in text.splitlines()[0]
    real = "The Secretary shall publish subsidy recipients in this annual report."
    fake = "The Secretary shall not publish subsidy recipients in this annual report."
    assert grounding.accept_quote(real, text)["grounded"] is True
    assert grounding.accept_quote(fake, text)["grounded"] is False
