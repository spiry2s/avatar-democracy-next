"""Offline replay of the 2026-11-11 live analyses.

The model output is the stored API JSON. The bill text is the server extract
from that deploy, kept as a snapshot: its stray spaces (``niewielki , pozytywny``)
are what the grounding tests below exercise. The PDF extractor still reproduces
the same text; newer pypdf releases only drop some stray spaces, so the
extract-match check ignores whitespace. No network and no model call.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from backend import extractors, grounding

FIXTURES = Path(__file__).resolve().parent / "fixtures"
RETEST = FIXTURES / "retest-2026-11-11"
CP1 = FIXTURES / "cp1"

# Counted characters, not Python len. Under the 40-character floor, but it is
# one complete sentence inside Art. 1 pkt 1, so the floor no longer rejects it.
_SHORT_PL_QUOTE = "Przepisy art. 44 stosuje się odpowiednio."


# Round 2 run 2 used the same server extracts as the earlier replays.
_EXTRACT = {
    "no_r2b.json": "no_server_extract_replay.txt",
    "no_r3.json": "no_server_extract_replay.txt",
    "pl_r2b.json": "pl_r2_server_extract_replay.txt",
    "pl_r3.json": "pl_r2_server_extract_replay.txt",
    "us_r2b.json": "us_server_extract_replay.txt",
}


def _load(name: str) -> tuple[str, dict]:
    payload = json.loads((RETEST / name).read_text(encoding="utf-8"))
    stem = name.replace(".json", "")
    extract = _EXTRACT.get(name, f"{stem}_server_extract_replay.txt")
    source = (RETEST / extract).read_text(encoding="utf-8")
    return source, payload["analysis"]


def _replay(source: str, analysis: dict) -> dict:
    """Run the live analysis through grounding again, quotes included."""
    data = {
        "title": analysis["title"],
        "title_quote": analysis.get("title_quote") or "",
        "plain_summary": analysis["plain_summary"],
        "plain_summary_quote": analysis.get("plain_summary_quote") or "",
        "sections": [
            {
                "section_id": section.get("section_id"),
                "heading": section.get("heading") or "",
                "summary": section.get("summary") or "",
                "significance": section.get("significance"),
                "quote": section.get("quote") or "",
                "quote_start": section.get("quote_start"),
                "quote_end": section.get("quote_end"),
            }
            for section in analysis["sections"]
        ],
        "red_flags": [
            {
                "type": flag.get("type"),
                "section": flag.get("section"),
                "description": flag.get("description") or "",
                "severity": flag.get("severity"),
                "quote": flag.get("quote") or "",
                "quote_start": flag.get("quote_start"),
                "quote_end": flag.get("quote_end"),
            }
            for flag in analysis["red_flags"]
        ],
        "beneficiaries": {"benefits": [], "costs": [], "regulated": []},
    }
    for claim in analysis.get("beneficiary_claims") or []:
        data["beneficiaries"][claim["group"]].append({
            "claim": claim.get("claim") or "",
            "quote": claim.get("quote") or "",
            "quote_start": claim.get("quote_start"),
            "quote_end": claim.get("quote_end"),
        })
    return grounding.apply_grounding(data, source)


def _pdf_matches_replay(pdf_name: str, replay_name: str) -> None:
    """Same text as the snapshot, ignoring whitespace only.

    pypdf 7 removes stray spaces inside words that pypdf 6 kept ("T oppe"),
    so an exact match would pin the extractor to one pypdf release. Every
    other character must still match, in order.
    """
    source = extractors.extract_text((CP1 / pdf_name).read_bytes(), "pdf")
    replay = (RETEST / replay_name).read_text(encoding="utf-8")
    assert re.sub(r"\s+", "", source) == re.sub(r"\s+", "", replay)


def test_retest_extracts_match_the_pdfs():
    _pdf_matches_replay("no_inns29l.pdf", "no_server_extract_replay.txt")
    _pdf_matches_replay("BILLS-119hr10943ih.pdf", "us_server_extract_replay.txt")
    _pdf_matches_replay("pl3305.pdf", "pl_r2_server_extract_replay.txt")


def test_norwegian_bare_paragraph_cites_ground_in_the_ledd_union():
    """Live run: § 15, § 32, § 42 and § 44 were section_unmatched. High sections 0/3."""
    source, live = _load("no.json")
    out = _replay(source, live)
    by_id = {section["section_id"]: section for section in out["sections"]}
    for section_id in ("§ 15", "§ 32", "§ 42", "§ 44"):
        assert live_section(live, section_id)["grounding_reason"] == "section_unmatched"
        assert by_id[section_id]["grounded"] is True
    high = [section for section in out["sections"] if section.get("significance") == "high"]
    assert [section["section_id"] for section in high] == ["§ 15", "§ 42", "§ 44"]
    assert sum(1 for section in high if section["grounded"]) == 3

    flags = {(flag["section"], flag["quote"]): flag for flag in out["red_flags"]}
    for section_id in ("§ 42", "§ 44", "§ 15"):
        live_flag = next(flag for flag in live["red_flags"] if flag["section"] == section_id)
        assert live_flag["grounding_reason"] == "section_unmatched"
        assert flags[(section_id, live_flag["quote"])]["grounded"] is True

    # A paraphrase and a citation that names only part II stay ungrounded.
    assert out["title_grounded"] is False
    assert out["title_grounding_reason"] == "title_not_in_quote"
    assert by_id["Del II og III"]["grounded"] is False
    assert by_id["Del II og III"]["grounding_reason"] == "quote_not_in_section"
    assert out["plain_summary_grounded"] is True
    for section_id in ("§ 2", "§ 34 d", "§ 41"):
        assert by_id[section_id]["grounded"] is True
        assert by_id[section_id]["grounding_reason"] == live_section(live, section_id)["grounding_reason"]
    assert out["grounding"]["beneficiary_claims_ungrounded"] == 0
    assert out["grounding"]["sections_ungrounded"] == 1
    assert out["grounding"]["red_flags_ungrounded"] == 0


def live_section(analysis: dict, section_id: str) -> dict:
    return next(section for section in analysis["sections"] if section["section_id"] == section_id)


def test_us_retest_stays_13_of_14_with_no_new_match():
    source, live = _load("us.json")
    out = _replay(source, live)
    assert out["title_grounded"] is False
    assert out["title_grounding_reason"] == live["title_grounding_reason"] == "title_not_in_quote"
    assert out["plain_summary_grounded"] is True
    assert out["plain_summary_grounding_reason"] == live["plain_summary_grounding_reason"]
    for kind in ("sections", "red_flags"):
        assert len(out[kind]) == len(live[kind])
        for got, was in zip(out[kind], live[kind]):
            assert got["grounded"] is was["grounded"] is True
            assert got["grounding_reason"] == was["grounding_reason"]
    assert len(out["beneficiary_claims"]) == len(live["beneficiary_claims"]) == 4
    for got, was in zip(out["beneficiary_claims"], live["beneficiary_claims"]):
        assert got["grounded"] is was["grounded"] is True
        assert got["grounding_reason"] == was["grounding_reason"]
    checked = 2 + len(out["sections"]) + len(out["red_flags"]) + len(out["beneficiary_claims"])
    grounded = checked - 1  # the paraphrased title
    assert checked == 14
    assert grounded == 13


def test_polish_inserted_article_and_punctuation_space():
    source, live = _load("pl_r2.json")
    out = _replay(source, live)
    by_id = {section["section_id"]: section for section in out["sections"]}
    assert by_id["Art. 1 pkt 1"]["grounded"] is True
    assert by_id["Art. 1 pkt 1"]["significance"] == "high"
    assert by_id["Art. 1 pkt 2"]["grounded"] is True
    assert by_id["Art. 2"]["grounded"] is True
    assert out["title_grounded"] is False
    assert out["title_grounding_reason"] == "title_not_in_quote"
    assert out["plain_summary_grounded"] is True

    long_flags = [
        flag for flag in out["red_flags"]
        if flag["quote"] != _SHORT_PL_QUOTE
    ]
    short_flags = [
        flag for flag in out["red_flags"]
        if flag["quote"] == _SHORT_PL_QUOTE
    ]
    assert len(long_flags) == 1 and long_flags[0]["grounded"] is True
    assert len(short_flags) == 3
    assert all(flag["grounded"] is True for flag in short_flags)
    assert all(flag["section"] == "Art. 1 pkt 1" or "pkt 1" in flag["section"] for flag in short_flags)
    # The floor itself is unchanged. The sentence is accepted because it is
    # the whole cited sentence, once, not because it clears 40 characters.
    assert not grounding.quote_meets_minimum(_SHORT_PL_QUOTE)

    assert out["grounding"]["beneficiary_claims_ungrounded"] == 0
    spaced = next(
        claim for claim in live["beneficiary_claims"]
        if claim["grounding_reason"] == "quote_not_in_source"
    )
    repaired = next(
        claim for claim in out["beneficiary_claims"]
        if claim["quote"] == spaced["quote"]
    )
    assert "niewielki, pozytywny" in repaired["quote"]
    assert "niewielki , pozytywny" in source
    assert repaired["grounded"] is True


def test_bare_paragraph_does_not_take_another_paragraph_or_a_longer_number():
    source = (
        "I\n"
        "I lov 9. mars 1973 nr. 14 om vern mot tobakksskader gjøres følgende endringer:\n"
        "§ 15 annet ledd skal lyde:\n"
        "Bevillingshavere skal betale en årlig avgift for å dekke myndighetenes kostnader til informasjon.\n"
        "§ 15 fjerde ledd skal lyde:\n"
        "Departementet kan gi forskrift om satser for og innbetaling av gebyrer og avgifter etter denne paragrafen.\n"
        "§ 32 tredje ledd skal lyde:\n"
        "Departementet kan i forskrift fastsette gebyrer for myndighetenes arbeid med ingredienser og utslipp.\n"
        "§ 150 skal lyde:\n"
        "Denne paragrafen hundre og femti gjelder et helt annet forhold enn paragraf femten i loven her.\n"
        "§ 15a skal lyde:\n"
        "Paragraf femten a gjelder et annet nummer enn paragraf femten uten bokstav og uten ledd.\n"
    )
    spans = grounding.bill_section_spans(source)
    fifteen = "Bevillingshavere skal betale en årlig avgift for å dekke myndighetenes kostnader til informasjon."
    fourth = "Departementet kan gi forskrift om satser for og innbetaling av gebyrer og avgifter etter denne paragrafen."
    other = "Departementet kan i forskrift fastsette gebyrer for myndighetenes arbeid med ingredienser og utslipp."
    hundred = "Denne paragrafen hundre og femti gjelder et helt annet forhold enn paragraf femten i loven her."
    letter = "Paragraf femten a gjelder et annet nummer enn paragraf femten uten bokstav og uten ledd."

    assert grounding.accept_quote(fifteen, source, cited_section="§ 15", spans=spans)["grounded"] is True
    assert grounding.accept_quote(fourth, source, cited_section="§ 15", spans=spans)["grounded"] is True
    missed = grounding.accept_quote(other, source, cited_section="§ 15", spans=spans)
    assert missed["grounded"] is False
    assert missed["grounding_reason"] == "quote_not_in_section"
    assert grounding.accept_quote(hundred, source, cited_section="§ 15", spans=spans)["grounded"] is False
    assert grounding.accept_quote(letter, source, cited_section="§ 15", spans=spans)["grounded"] is False
    assert grounding.accept_quote(fifteen, source, cited_section="§ 150", spans=spans)["grounded"] is False
    assert grounding.accept_quote(fifteen, source, cited_section="§ 15a", spans=spans)["grounded"] is False
    assert grounding.accept_quote(hundred, source, cited_section="§ 150", spans=spans)["grounded"] is True
    assert grounding.accept_quote(letter, source, cited_section="§ 15a", spans=spans)["grounded"] is True
    # A named ledd still does not borrow the other ledd.
    assert grounding.accept_quote(fifteen, source, cited_section="§ 15 annet ledd", spans=spans)["grounded"] is True
    assert grounding.accept_quote(fifteen, source, cited_section="§ 15 fjerde ledd", spans=spans)["grounded"] is False
    assert grounding.section_label_key("§ 15") == (("paragraph", "15"),)
    assert grounding.section_label_key("§ 150") == (("paragraph", "150"),)
    assert grounding.section_label_key("§ 15a") == (("paragraph", "15a"),)


def test_a_plain_paragraph_span_is_not_widened_to_ledd_spans():
    source = (
        "§ 15 skal lyde:\n"
        "Hele paragraf femten skal lyde slik at dette er den eneste teksten i det vanlige spennet her.\n"
        "§ 15 annet ledd skal lyde:\n"
        "Dette leddet ligger utenfor det vanlige spennet og skal ikke treffe et bart paragrafsitat.\n"
    )
    spans = grounding.bill_section_spans(source)
    plain = "Hele paragraf femten skal lyde slik at dette er den eneste teksten i det vanlige spennet her."
    ledd = "Dette leddet ligger utenfor det vanlige spennet og skal ikke treffe et bart paragrafsitat."
    assert grounding.accept_quote(plain, source, cited_section="§ 15", spans=spans)["grounded"] is True
    assert grounding.accept_quote(ledd, source, cited_section="§ 15", spans=spans)["grounded"] is False
    assert grounding.accept_quote(ledd, source, cited_section="§ 15 annet ledd", spans=spans)["grounded"] is True


def test_the_same_paragraph_under_two_parts_is_not_a_unique_match():
    """The extractor records the roman part, not the act title. Two parts clash."""
    source = (
        "I\n"
        "I lov 9. mars 1973 nr. 14 om vern mot tobakksskader gjøres følgende endringer:\n"
        "§ 15 annet ledd skal lyde:\n"
        "Bevillingshavere skal betale en årlig avgift for å dekke myndighetenes kostnader til informasjon.\n"
        "II\n"
        "I lov 10. februar 2017 nr. 5 om endringer i en annen lov gjøres følgende endringer:\n"
        "§ 15 fjerde ledd skal lyde:\n"
        "Departementet kan gi forskrift om satser for og innbetaling av gebyrer etter denne paragrafen.\n"
    )
    spans = grounding.bill_section_spans(source)
    quote = "Bevillingshavere skal betale en årlig avgift for å dekke myndighetenes kostnader til informasjon."
    bare = grounding.accept_quote(quote, source, cited_section="§ 15", spans=spans)
    assert bare["grounded"] is False
    assert bare["grounding_reason"] == "section_ambiguous"
    scoped = grounding.accept_quote(quote, source, cited_section="Del I § 15", spans=spans)
    assert scoped["grounded"] is True


def test_art_44a_matches_the_inserting_point_and_not_a_shorter_number():
    source = (RETEST / "pl_r2_server_extract_replay.txt").read_text(encoding="utf-8")
    spans = grounding.bill_section_spans(source)
    inserted = (
        "Na wniosek adresata doręczenie może być dokonane na wskazany "
        "przez niego adres skrytki pocztowej."
    )
    point_two = "Przepisy art. 44 i art. 44a stosuje się odpowiednio."
    assert grounding.accept_quote(inserted, source, cited_section="art. 44a", spans=spans)["grounded"] is True
    assert grounding.accept_quote(inserted, source, cited_section="Art. 1 pkt 1", spans=spans)["grounded"] is True
    assert grounding.accept_quote(
        inserted, source, cited_section="Art. 1 pkt 1 (nowy art. 44a)", spans=spans
    )["grounded"] is True
    assert grounding.accept_quote(point_two, source, cited_section="Art. 1 pkt 2", spans=spans)["grounded"] is True
    assert grounding.accept_quote(inserted, source, cited_section="Art. 1 pkt 2", spans=spans)["grounded"] is False
    assert grounding.accept_quote(point_two, source, cited_section="art. 44a", spans=spans)["grounded"] is False
    assert grounding.accept_quote(inserted, source, cited_section="art. 44", spans=spans)["grounded"] is False
    assert grounding.accept_quote(inserted, source, cited_section="art. 4", spans=spans)["grounded"] is False
    assert not any(
        any(kind == "art" and number == "44a" for kind, number in span["key"])
        for span in spans
    )


def test_a_space_before_punctuation_folds_and_a_missing_mark_does_not():
    assert grounding.fold_for_match("niewielki , pozytywny")[0] == grounding.fold_for_match("niewielki, pozytywny")[0]
    assert grounding.fold_for_match("Art. 44a .")[0] == grounding.fold_for_match("Art. 44a.")[0]
    assert grounding.fold_for_match("niewielki , pozytywny")[0] != grounding.fold_for_match("niewielki pozytywny")[0]
    assert grounding.fold_for_match("art. 44")[0] == "art. 44"


def _grounded_tally(out: dict) -> tuple[int, int]:
    rows = [out["title_grounded"], out["plain_summary_grounded"]]
    for key in ("sections", "red_flags", "beneficiary_claims"):
        rows.extend(item["grounded"] for item in out[key])
    return sum(1 for item in rows if item), len(rows)


def test_round2_run2_replays_keep_real_rejections_and_ground_short_sentences():
    """no/pl/us r2b, plus the earlier fixtures, against the server extracts.

    Before this change the replays were no.json 21/23, no_r2b 25/28,
    pl_r2 9/13, pl_r2b 9/11, us.json 13/14, us_r2b 12/13. The one-line
    repeal and the one Polish sentence are grounded. A beneficiary claim
    that names Mattilsynet, and one that names HHS, are withheld: those
    names are not in the bill, even though the attached quote is.
    """
    expected = {
        "no.json": 21,
        "no_r2b.json": 26,
        "pl_r2.json": 12,
        "pl_r2b.json": 10,
        "us.json": 13,
        "us_r2b.json": 11,
    }
    totals = {
        "no.json": 23,
        "no_r2b.json": 28,
        "pl_r2.json": 13,
        "pl_r2b.json": 11,
        "us.json": 14,
        "us_r2b.json": 13,
    }
    for name, grounded in expected.items():
        source, live = _load(name)
        out = _replay(source, live)
        got, total = _grounded_tally(out)
        assert total == totals[name]
        assert got == grounded, name
        assert out["title_grounded"] is False
        assert out["title_grounding_reason"] == "title_not_in_quote"

    no_source, no_live = _load("no.json")
    no_out = _replay(no_source, no_live)
    parted = next(section for section in no_out["sections"] if section["section_id"] == "Del II og III")
    assert parted["grounded"] is False
    assert parted["grounding_reason"] == "quote_not_in_section"

    no_b_source, no_b = _load("no_r2b.json")
    no_b_out = _replay(no_b_source, no_b)
    repeal = next(section for section in no_b_out["sections"] if section["section_id"] == "§ 38 syvende ledd")
    assert repeal["grounded"] is True
    repeal_flag = next(flag for flag in no_b_out["red_flags"] if flag["section"] == "§ 38 syvende ledd")
    assert repeal_flag["grounded"] is True
    assert repeal_flag["quote"] == "§ 38 syvende ledd oppheves."
    part_two = next(section for section in no_b_out["sections"] if section["section_id"] == "Del II (§ 37 a)")
    assert part_two["grounded"] is True
    commencement = next(section for section in no_b_out["sections"] if section["section_id"] == "Del III (ikrafttredelse)")
    assert commencement["grounded"] is True
    mattilsynet = next(claim for claim in no_b_out["beneficiary_claims"] if "Mattilsynet" in claim["claim"])
    assert mattilsynet["grounded"] is False
    assert mattilsynet["grounding_reason"] == "name_not_in_bill"
    assert mattilsynet["withheld_from_avatar"] is True

    us_source, us_b = _load("us_r2b.json")
    us_out = _replay(us_source, us_b)
    hhs = next(claim for claim in us_out["beneficiary_claims"] if "HHS" in claim["claim"])
    assert hhs["grounded"] is False
    assert hhs["grounding_reason"] == "name_not_in_bill"

    pl_source, pl_b = _load("pl_r2b.json")
    pl_out = _replay(pl_source, pl_b)
    short = next(flag for flag in pl_out["red_flags"] if flag["quote"] == _SHORT_PL_QUOTE)
    assert short["grounded"] is True
    assert short["section"] == "Art. 1 pkt 1"


def test_bracketed_section_is_combined_and_a_point_note_stays_the_point():
    no_source = (RETEST / "no_server_extract_replay.txt").read_text(encoding="utf-8")
    no_spans = grounding.bill_section_spans(no_source)
    paragraph_42 = (
        "Departementet kan også forby produksjon av produktkategorier som er forbudt "
        "å innføre og selge i medhold av første ledd."
    )
    paragraph_44 = (
        "Den som forsettlig eller uaktsomt overtrer forbud "
        "eller påbud gitt i eller i medhold av denne lov straffes "
        "med bøter eller fengsel inntil seks måneder."
    )
    too_wide = grounding.accept_quote(paragraph_42, no_source, cited_section="Del I (§ 44)", spans=no_spans)
    assert too_wide["grounded"] is False
    assert too_wide["grounding_reason"] == "quote_not_in_section"
    assert grounding.accept_quote(paragraph_44, no_source, cited_section="Del I (§ 44)", spans=no_spans)["grounded"] is True
    assert grounding._citation_text("Del I (§ 44)") == "Del I § 44"
    other = grounding.accept_quote(
        paragraph_44, no_source, cited_section="§ 42 (produksjonsforbud)", spans=no_spans
    )
    assert other["grounded"] is False

    pl_source = (RETEST / "pl_r2_server_extract_replay.txt").read_text(encoding="utf-8")
    pl_spans = grounding.bill_section_spans(pl_source)
    inserted = (
        "Na wniosek adresata doręczenie może być dokonane na wskazany "
        "przez niego adres skrytki pocztowej."
    )
    point_two = "Przepisy art. 44 i art. 44a stosuje się odpowiednio."
    cite = "Art. 1 pkt 1 (nowy art. 44a)"
    assert grounding._citation_text(cite) == "Art. 1 pkt 1"
    assert grounding.accept_quote(inserted, pl_source, cited_section=cite, spans=pl_spans)["grounded"] is True
    # The bracket is the inserted article in pkt 1, not a cite of all of Art. 1.
    assert grounding.accept_quote(point_two, pl_source, cited_section=cite, spans=pl_spans)["grounded"] is False
    assert grounding.accept_quote(inserted, pl_source, cited_section="Art. 1", spans=pl_spans)["grounded"] is True


def test_a_short_fragment_and_a_repeated_sentence_stay_too_short():
    source = (
        "I\n"
        "I lov 9. mars 1973 nr. 14 om vern mot tobakksskader gjøres følgende endringer:\n"
        "§ 9 Kort hjemmel\n"
        "§ 10 skal lyde:\n"
        "Kort setning her.\n"
        "Kort setning her.\n"
        "Denne paragrafen fortsetter med mer tekst så sitatet ikke er hele spennet alene.\n"
    )
    spans = grounding.bill_section_spans(source)
    fragment = grounding.accept_quote("Kort hjemmel", source, cited_section="§ 9", spans=spans)
    assert fragment["grounded"] is False
    assert fragment["grounding_reason"] == "quote_too_short"
    repeated = grounding.accept_quote("Kort setning her.", source, cited_section="§ 10", spans=spans)
    assert repeated["grounded"] is False
    assert repeated["grounding_reason"] == "quote_too_short"
    # The same words once, after a sentence boundary, clear the floor.
    once = (
        "§ 11 skal lyde:\n"
        "Innledning er ferdig. Kort setning her.\n"
        "Denne paragrafen fortsetter med mer tekst så sitatet ikke er hele spennet alene.\n"
    )
    once_source = source + once
    once_spans = grounding.bill_section_spans(once_source)
    # § 10 still has the sentence twice, so it stays rejected. § 11 has it once,
    # but the words also occur in § 10, and the cited span is only § 11.
    single = grounding.accept_quote("Kort setning her.", once_source, cited_section="§ 11", spans=once_spans)
    assert single["grounded"] is True
    whole = grounding.accept_quote("§ 9 Kort hjemmel", source, cited_section="§ 9", spans=spans)
    assert whole["grounded"] is True
    assert not grounding.quote_meets_minimum("§ 9 Kort hjemmel")
    mid = (
        "§ 12 skal lyde:\n"
        "Dette er ikke Kort setning her. og mer tekst som fyller ut paragrafen slik at sitatet ikke er hele spennet.\n"
    )
    mid_source = source + mid
    mid_spans = grounding.bill_section_spans(mid_source)
    buried = grounding.accept_quote("Kort setning her.", mid_source, cited_section="§ 12", spans=mid_spans)
    assert buried["grounded"] is False
    assert buried["grounding_reason"] == "quote_too_short"


def test_plain_paragraphs_in_one_part_do_not_widen_through_the_bracket():
    source = (
        "I\n"
        "I lov 9. mars 1973 nr. 14 om vern mot tobakksskader gjøres følgende endringer:\n"
        "§ 42 skal lyde:\n"
        "Departementet kan forby produksjon av produktkategorier som allerede er forbudt å selge her.\n"
        "§ 44 skal lyde:\n"
        "Den som overtrer forbudet straffes med bøter eller fengsel inntil seks måneder etter loven.\n"
    )
    spans = grounding.bill_section_spans(source)
    quote_42 = "Departementet kan forby produksjon av produktkategorier som allerede er forbudt å selge her."
    quote_44 = "Den som overtrer forbudet straffes med bøter eller fengsel inntil seks måneder etter loven."
    rejected = grounding.accept_quote(quote_42, source, cited_section="Del I (§ 44)", spans=spans)
    assert rejected["grounded"] is False
    assert rejected["grounding_reason"] == "quote_not_in_section"
    assert grounding.accept_quote(quote_44, source, cited_section="Del I (§ 44)", spans=spans)["grounded"] is True


def test_a_list_number_or_a_heading_label_is_not_support():
    """"2." and "Art. 2." are not provisions. The short sentences still are."""
    no_source = (RETEST / "no_server_extract_replay.txt").read_text(encoding="utf-8")
    no_spans = grounding.bill_section_spans(no_source)
    listed = grounding.accept_quote("2.", no_source, cited_section="Del III", spans=no_spans)
    assert listed["grounded"] is False
    assert listed["grounding_reason"] == "quote_too_short"
    for marker in ("3.", "I", "II", "ledd.", "oppheves."):
        hit = grounding.accept_quote(marker, no_source, cited_section="Del III", spans=no_spans)
        assert hit["grounded"] is False
    repeal = "§ 38 syvende ledd oppheves."
    assert grounding.accept_quote(
        repeal, no_source, cited_section="§ 38 syvende ledd", spans=no_spans
    )["grounded"] is True
    assert grounding.accept_quote(repeal, no_source, cited_section="§ 38", spans=no_spans)["grounded"] is True
    wrong = grounding.accept_quote(repeal, no_source, cited_section="§ 41", spans=no_spans)
    assert wrong["grounded"] is False
    assert wrong["grounding_reason"] == "quote_not_in_section"
    assert not grounding.quote_meets_minimum(repeal)

    pl_source = (RETEST / "pl_r2_server_extract_replay.txt").read_text(encoding="utf-8")
    pl_spans = grounding.bill_section_spans(pl_source)
    label = grounding.accept_quote("Art. 2.", pl_source, cited_section="Art. 2", spans=pl_spans)
    assert label["grounded"] is False
    assert label["grounding_reason"] == "quote_too_short"
    number = grounding.accept_quote("2.", pl_source, cited_section="Art. 2", spans=pl_spans)
    assert number["grounded"] is False
    assert grounding.accept_quote(
        _SHORT_PL_QUOTE, pl_source, cited_section="Art. 1 pkt 1", spans=pl_spans
    )["grounded"] is True
    assert not grounding.quote_meets_minimum(_SHORT_PL_QUOTE)

    us_source = (
        "Sec. 2. Counsel for children\n"
        "The Secretary shall provide counsel to every child in this proceeding today.\n"
        "Sec. 3. Later rules\n"
        "The Secretary shall publish the rule.\n"
        "2. The Secretary shall keep a separate record of that publication for the public.\n"
    )
    us_spans = grounding.bill_section_spans(us_source)
    section_label = grounding.accept_quote("Sec. 2.", us_source, cited_section="Sec. 2", spans=us_spans)
    assert section_label["grounded"] is False
    assert section_label["grounding_reason"] == "quote_too_short"
    list_number = grounding.accept_quote("2.", us_source, cited_section="Sec. 3", spans=us_spans)
    assert list_number["grounded"] is False
    assert list_number["grounding_reason"] == "quote_too_short"
    counsel = "The Secretary shall provide counsel to every child in this proceeding today."
    assert grounding.accept_quote(counsel, us_source, cited_section="Sec. 2", spans=us_spans)["grounded"] is True


def test_bare_roman_part_cites_ground_only_when_the_bill_has_those_parts():
    source = (RETEST / "no_server_extract_replay.txt").read_text(encoding="utf-8")
    spans = grounding.bill_section_spans(source)
    commencement = (
        "Endringene i I gjelder fra den tiden Kongen bestemmer. "
        "Kongen kan sette i kraft de enkelte bestemmelsene til ulik tid."
    )
    part_two = (
        "I lov 10. februar 2017 nr. 5 om endringer i tobakksskadeloven "
        "(gjennomføring av direktiv 2014/40/EU og standardiserte tobakkspakninger) "
        "gjøres følgende endringer: § 37 a oppheves."
    )
    other = (
        "Departementet kan også forby produksjon av produktkategorier som er forbudt "
        "å innføre og selge i medhold av første ledd."
    )
    assert grounding.section_label_key("III") is None
    assert grounding.section_label_key("II og III") is None
    assert grounding.accept_quote(commencement, source, cited_section="III", spans=spans)["grounded"] is True
    assert grounding.accept_quote(commencement, source, cited_section="II", spans=spans)["grounded"] is False
    assert grounding.accept_quote(
        commencement, source, cited_section="II og III", spans=spans
    )["grounded"] is True
    enacted = grounding.accept_quote(
        part_two, source, cited_section="II (§ 37 a oppheves)", spans=spans
    )
    assert enacted["grounded"] is True
    assert grounding.accept_quote(
        other, source, cited_section="II (§ 37 a oppheves)", spans=spans
    )["grounded"] is False
    # "Del II og III" still names Del II. The commencement quote stays outside it.
    named = grounding.accept_quote(commencement, source, cited_section="Del II og III", spans=spans)
    assert named["grounded"] is False
    assert named["grounding_reason"] == "quote_not_in_section"

    plain = (
        "Sec. 2. Counsel for children\n"
        "The Secretary shall provide counsel to every child in this proceeding today.\n"
        "Sec. 3. Later rules\n"
        "The Secretary shall publish a later rule for adults outside section two.\n"
    )
    plain_spans = grounding.bill_section_spans(plain)
    assert not grounding._bill_has_roman_parts(plain_spans)
    counsel = "The Secretary shall provide counsel to every child in this proceeding today."
    later = "The Secretary shall publish a later rule for adults outside section two."
    bare = grounding.accept_quote(counsel, plain, cited_section="II", spans=plain_spans)
    assert bare["grounded"] is False
    assert bare["grounding_reason"] == "section_unmatched"
    assert grounding.accept_quote(later, plain, cited_section="II og III", spans=plain_spans)["grounded"] is False
    assert grounding.accept_quote(counsel, plain, cited_section="Sec. 2", spans=plain_spans)["grounded"] is True
    assert grounding.accept_quote(later, plain, cited_section="Sec. 2", spans=plain_spans)["grounded"] is False

    doubled = (
        "II\n"
        "I lov 1. januar 2000 nr. 1 om den første loven gjøres følgende endringer:\n"
        "§ 1 skal lyde:\n"
        "Første lovens tekst er lang nok til å være et vanlig avsnitt i loven her.\n"
        "II\n"
        "I lov 2. februar 2001 nr. 2 om den andre loven gjøres følgende endringer:\n"
        "§ 2 skal lyde:\n"
        "Andre lovens tekst er lang nok til å være et vanlig avsnitt i loven her.\n"
    )
    doubled_spans = grounding.bill_section_spans(doubled)
    first = "Første lovens tekst er lang nok til å være et vanlig avsnitt i loven her."
    ambiguous = grounding.accept_quote(first, doubled, cited_section="II", spans=doubled_spans)
    assert ambiguous["grounded"] is False
    assert ambiguous["grounding_reason"] == "section_ambiguous"


def test_round3_replays_keep_earlier_grounds_and_pick_up_roman_parts():
    """pl_r3 and no_r3 against the same server extracts as the earlier runs."""
    pl_source, pl_live = _load("pl_r3.json")
    pl_out = _replay(pl_source, pl_live)
    pl_got, pl_total = _grounded_tally(pl_out)
    assert (pl_got, pl_total) == (10, 11)
    assert pl_out["title_grounded"] is False
    assert all(section["grounded"] for section in pl_out["sections"])
    assert all(flag["grounded"] for flag in pl_out["red_flags"])

    no_source, no_live = _load("no_r3.json")
    no_out = _replay(no_source, no_live)
    no_got, no_total = _grounded_tally(no_out)
    assert (no_got, no_total) == (23, 24)
    assert no_out["title_grounded"] is False
    part_two = next(section for section in no_out["sections"] if section["section_id"] == "II (§ 37 a oppheves)")
    assert part_two["grounded"] is True
    part_three = next(section for section in no_out["sections"] if section["section_id"] == "III")
    assert part_three["grounded"] is True
    part_flag = next(flag for flag in no_out["red_flags"] if flag["section"] == "III")
    assert part_flag["grounded"] is True
