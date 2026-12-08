"""Critic checkpoint 1: real quotes ground against the real PDFs.

No network and no model. The quotes are the live API responses. The Critic
checked that all 15 US quotes and all 27 Norwegian quotes are in the bills.
One Norwegian beneficiary quote drops a single ``a.`` list marker; the
matcher allows that one omission and still rejects a second omission or a
changed word (see test_pdf_normalize.py).
"""

from __future__ import annotations

import json
from pathlib import Path

from backend import extractors, grounding

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "cp1"


def _extract(name: str) -> str:
    return extractors.extract_text((FIXTURES / name).read_bytes(), "pdf")


def _quotes(payload: dict) -> list[tuple[str, str | None, str, bool]]:
    analysis = payload["analysis"]
    found: list[tuple[str, str | None, str, bool]] = [
        ("title", None, analysis["title_quote"], True),
        ("summary", None, analysis["plain_summary_quote"], False),
    ]
    for section in analysis["sections"]:
        found.append(("section", section.get("section_id"), section.get("quote") or "", False))
    for flag in analysis["red_flags"]:
        found.append(("flag", flag.get("section"), flag.get("quote") or "", False))
    for claim in analysis.get("beneficiary_claims") or []:
        found.append(("beneficiary", None, claim.get("quote") or "", False))
    return found


def _ground_all(name: str, pdf: str) -> None:
    payload = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    source = _extract(pdf)
    spans = grounding.bill_section_spans(source)
    failures = []
    for kind, section, quote, for_title in _quotes(payload):
        if section:
            located = grounding.accept_quote(
                quote, source, cited_section=section, spans=spans, for_title=for_title
            )
        else:
            located = grounding.accept_quote(quote, source, for_title=for_title)
        if not located["grounded"]:
            failures.append((kind, section, located["grounding_reason"], quote[:80]))
    assert failures == []


def test_us_hr10943_quotes_ground_in_the_cited_section():
    payload = json.loads((FIXTURES / "us.json").read_text(encoding="utf-8"))
    assert len(_quotes(payload)) == 15
    _ground_all("us.json", "BILLS-119hr10943ih.pdf")
    source = _extract("BILLS-119hr10943ih.pdf")
    assert "VerDate" not in source
    assert "Homeland Security" in source
    assert "Counsel for Kids Act" in source
    fake = source.replace("Homeland Security", "Homeland Treasury", 1)
    quote = "the Secretary or the Secretary of Homeland Security, and who are not described in subsection"
    assert grounding.accept_quote(quote, source)["grounded"] is True
    assert grounding.accept_quote(quote, fake)["grounded"] is False


def test_norwegian_innstilling_quotes_ground_including_amendment_headings():
    payload = json.loads((FIXTURES / "no.json").read_text(encoding="utf-8"))
    quotes = _quotes(payload)
    assert len(quotes) == 27
    # The one quote that drops the list marker is still in this set.
    assert any(quote.startswith("Bevillingshavere skal betale") and "a. gjennomføring" not in quote for _k, _s, quote, _t in quotes)
    _ground_all("no.json", "no_inns29l.pdf")
    source = _extract("no_inns29l.pdf")
    analysis = payload["analysis"]
    assert grounding.accept_quote(analysis["title_quote"], source, for_title=True)["grounded"] is True
    assert grounding.title_inside_quote(analysis["title"], analysis["title_quote"]) is False
    spans = grounding.bill_section_spans(source)
    keys = [span["key"] for span in spans]
    assert (("part", "i"), ("paragraph", "15"), ("ledd", "annet ledd")) in keys
    assert (("part", "i"), ("paragraph", "34d")) in keys
    assert (("part", "iii"),) in keys
    assert "Innst. 29 L –" not in source
    changed = analysis["plain_summary_quote"].replace("2019/904/EU", "2019/999/EU")
    assert grounding.accept_quote(changed, source)["grounded"] is False


def test_sejm_uzasadnienie_is_not_an_article_and_art_44a_matches_itself():
    source = _extract("pl3305.pdf")
    spans = grounding.bill_section_spans(source)
    keys = [span["key"] for span in spans]
    # „Art. 44a after "w brzmieniu:" stays inside pkt 1. It is not its own article.
    assert (("art", "1"), ("pkt", "1")) in keys
    assert (("art", "1"), ("pkt", "2")) in keys
    assert not any(
        any(kind == "art" and number == "44a" for kind, number in key) for key in keys
    )
    assert not any("ust" in dict(key) for key in keys)
    assert "Potrzeba i cel" in source
    assert all("Potrzeba" not in source[span["start"] : span["end"]] for span in spans)

    inserted = (
        "Na wniosek adresata doręczenie może być dokonane na wskazany "
        "przez niego adres skrytki pocztowej."
    )
    assert grounding.accept_quote(inserted, source, cited_section="art. 44a", spans=spans)["grounded"] is True
    assert grounding.accept_quote(inserted, source, cited_section="Art. 2", spans=spans)["grounded"] is False

    marker = "Projektowana ustawa jest reakcją Komisji do Spraw Petycji"
    start = source.find(marker)
    assert start >= 0
    sentence = source[start : source.find(".", start) + 1]
    assert len(sentence) > 40
    located = grounding.accept_quote(sentence, source, cited_section="Art. 2", spans=spans)
    assert located["grounded"] is False
    assert located["grounding_reason"] == "quote_not_in_section"
    assert grounding.accept_quote(sentence, source)["grounded"] is True


def test_amendment_headings_and_roman_parts_match_the_citation():
    source = (
        "I\n"
        "I lov 9. mars 1973 nr. 14 om vern mot tobakksskader gjøres følgende endringer:\n"
        "§ 15 annet ledd skal lyde:\n"
        "Bevillingshavere skal betale en årlig avgift for informasjon og holdningsskapende arbeid.\n"
        "§ 15 fjerde ledd skal lyde:\n"
        "Departementet kan gi forskrift om satser for og innbetaling av gebyrer og avgifter etter denne paragrafen.\n"
        "§ 34 d skal lyde:\n"
        "§ 34 d Godkjenningsordning for nye tobakks- og nikotinprodukter\n"
        "Helsedirektoratet skal ta stilling til en søknad om godkjenning av et nytt produkt senest innen seks måneder.\n"
        "§ 42 nytt annet ledd skal lyde:\n"
        "Departementet kan også forby produksjon av produktkategorier som er forbudt å innføre og selge.\n"
        "§ 44 første og annet ledd skal lyde:\n"
        "Dersom overtredelsen er særlig grov, er straffen bøter eller fengsel inntil 2 år for den handlingen.\n"
        "§ 37 a oppheves.\n"
        "II\n"
        "I lov 10. februar 2017 nr. 5 om endringer i tobakksskadeloven gjøres følgende endringer:\n"
        "§ 37 a oppheves.\n"
        "III\n"
        "1. Endringene i I gjelder fra den tiden Kongen bestemmer for de enkelte reglene.\n"
        "§ 38 syvende ledd oppheves.\n"
    )
    # The repeal lines above are placed so each citation has one home.
    # § 37 a inside part II is the one Del II names. The earlier line is in part I
    # only if it sits before II. Both exist; Del II – § 37 a prefers the part that
    # contains the quote, and a bare § 37 a that occurs twice is ambiguous.
    spans = grounding.bill_section_spans(source)
    quoted = "Bevillingshavere skal betale en årlig avgift for informasjon og holdningsskapende arbeid."
    assert grounding.accept_quote(quoted, source, cited_section="§ 15 annet ledd", spans=spans)["grounded"] is True
    assert grounding.accept_quote(quoted, source, cited_section="§ 15 fjerde ledd", spans=spans)["grounded"] is False
    months = "Helsedirektoratet skal ta stilling til en søknad om godkjenning av et nytt produkt senest innen seks måneder."
    assert grounding.accept_quote(months, source, cited_section="§ 34 d", spans=spans)["grounded"] is True
    penalty = "Dersom overtredelsen er særlig grov, er straffen bøter eller fengsel inntil 2 år for den handlingen."
    assert grounding.accept_quote(penalty, source, cited_section="§ 44 annet ledd", spans=spans)["grounded"] is True
    assert grounding.accept_quote(penalty, source, cited_section="§ 44 første ledd", spans=spans)["grounded"] is True
    produced = "Departementet kan også forby produksjon av produktkategorier som er forbudt å innføre og selge."
    assert grounding.accept_quote(produced, source, cited_section="§ 42 nytt annet ledd", spans=spans)["grounded"] is True
    assert grounding.accept_quote(produced, source, cited_section="§ 42 annet ledd", spans=spans)["grounded"] is False
    commencement = "Endringene i I gjelder fra den tiden Kongen bestemmer for de enkelte reglene."
    assert grounding.accept_quote(commencement, source, cited_section="Del III", spans=spans)["grounded"] is True

    part_two = (
        "I lov 10. februar 2017 nr. 5 om endringer i tobakksskadeloven gjøres følgende endringer: "
        "§ 37 a oppheves."
    )
    assert grounding.accept_quote(part_two, source, cited_section="Del II – § 37 a", spans=spans)["grounded"] is True


def test_polish_numbered_justification_headings_are_not_ustepy():
    source = (
        "Art. 1. W ustawie wprowadza się następujące zmiany o doręczaniu pism na skrytkę pocztową.\n"
        "1) po art. 44 dodaje się art. 44a w brzmieniu:\n"
        "   „Art. 44a. Na wniosek adresata doręczenie może być dokonane na wskazany przez niego adres skrytki pocztowej.\n"
        "Art. 2. Ustawa wchodzi w życie po upływie 6 miesięcy od dnia ogłoszenia.\n"
        "UZASADNIENIE\n"
        "1. Potrzeba i cel uchwalenia ustawy\n"
        "Projektowana ustawa jest reakcją Komisji do Spraw Petycji na petycję o skrytki pocztowe.\n"
        "2. Stan w dziedzinie, która ma być unormowana\n"
        "Kodeks postępowania administracyjnego stanowi, że pisma doręcza się osobom fizycznym w ich mieszkaniu.\n"
    )
    spans = grounding.bill_section_spans(source)
    assert not any(any(kind == "ust" for kind, _number in span["key"]) for span in spans)
    need = "Projektowana ustawa jest reakcją Komisji do Spraw Petycji na petycję o skrytki pocztowe."
    located = grounding.accept_quote(need, source, cited_section="Art. 2", spans=spans)
    assert located["grounded"] is False
    assert located["grounding_reason"] == "quote_not_in_section"
    own = "Na wniosek adresata doręczenie może być dokonane na wskazany przez niego adres skrytki pocztowej."
    assert grounding.accept_quote(own, source, cited_section="art. 44a", spans=spans)["grounded"] is True
    assert grounding.section_label_key("§ 34 d") == (("paragraph", "34d"),)
    assert grounding.section_label_key("§ 15 annet ledd") == (
        ("paragraph", "15"),
        ("ledd", "annet ledd"),
    )
    assert grounding.section_label_key("Del III") == (("part", "iii"),)
