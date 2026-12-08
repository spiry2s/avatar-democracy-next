# CHANGES — AI Avatar Democracy v1.1 → v1.2

**Inputs:**
- `v1.1-gap-list.md`. Its numbered items are referred to here as **G1–G11**.
- `audit-rows.md` / `.json`, the 41-row claims audit. Rows are referred to as **#n**.
- The original audit HTML.
- The author's decision on framing.
- Finalization inputs: the Critic's review (`/workspace/avatar-critic/v1.2-review.md`, items **B1–B2**, **N1–N10**, overclaims **O1–O6**) and the Researcher's fact-check (`/workspace/avatar-audit/v1.2-factcheck.md`, items **F1–F6**). Where the two disagree on facts, the fact-check governs.

The first v1.2 draft took every new fact and source from the audit rows or the gap list. The finalization pass added sources only from the fact-check (references R39–R47).

**Length:** 10,939 words including references (`wc -w`; v1.1: 9,748). To stay under 11,000, the v1.0 → v1.1 history notes were removed from the body (they remain in `CHANGES-v1.1.md`), and DD22–37, Part 7, the verification list, the Part 10 expert list and Appendix B were compressed. The finalization pass offset its additions by tightening Parts 1, 2, 3 (H12, H15), 5, 7, 8 and 10, the Preface and Appendix B. No claims were removed by that tightening.

## Author decision: two framings (#33, #34, G3)

| Change | Where | Audit basis |
|---|---|---|
| The author's premise ("AI will take over most governing work") is stated as a premise, rated **Unverified** | Part 2B | #33 |
| **Framing A** (Avatars carry out citizen will): claim, defense, failure modes, evidence balance | Part 2B | #9, #11b, #16, #19, #20, #24, #26 |
| **Framing B** (the author's "decoration" view, stated respectfully): claim, defense, failure modes including the parliamentary-monarchy legitimacy objection, evidence balance | Part 2B | #33, #34, #35, #36, #4 |
| Table of design differences (legitimacy, no-view default, benchmark, override, maintainer governance, the "is not" list) | Part 2B | #34 (the two framings need different defenses) |
| What evidence would decide between the framings (review/override trend, fidelity, perceived-legitimacy survey, how executive-AI cases resolve). No winner is picked | Part 2B; Stage 0 in Part 8 | #33, #34, #36 |
| Part 2 "is not" list conditioned on the framing | Part 2 | #34 |
| H1 marked as Framing A's legitimacy claim | Part 3 | #34 |
| Part 9: the premise is not a finding; the paper does not claim either framing is correct | Part 9 | #33, #34 |
| New Part 6 item, "Framing drift" (A turning into B unnoticed) | Part 6 | #34 |

## Gap list

| Gap | Change | Audit rows |
|---|---|---|
| **G1** Demoex "refused to cooperate" | Removed. Replaced with the documented record: seats in 2002, 2006 and 2010; after the 2013 merger into Direktdemokraterna, national campaigning drew resources away from Vallentuna and the seat was lost in 2014 (Norbäck, R40); Demoex's own history says cooperation with other parties failed (R39). The platform changed in 2004 (R39); the vendor bankruptcy is Unverified. Flux deregistered federally in 2022 (membership thresholds) and its ACT branch in 2021. The documented proximate causes are described as institutional, scaling stays Unsupported, and both cases predate LLMs; the author's view that the climate has changed since 2014 is noted (Part 8, "Historical caution") | #22, #28, #30 |
| **G2** Table 2A row for the mandate parties | Rewritten. Demoex 2002–2014 (1.7/2.9/1.76%; the ~$2,000 budget is flagged as secondary). Geraldton seat added (councillor term usually cited as 2015–19; party seat count 2017–19). Vote shares restored from official results: Flux 0.15% in the 2016 Senate (AEC, R41); Net Party 21,943 votes, 1.11%, Buenos Aires 2013, no seat (R42) | #19, #22, #31, #32 |
| **G3** Thesis vs. author's premise | Handled by Part 2B (above) instead of the gap list's suggested one-line fix, following the author's decision to present both framings | #33, #34 |
| **G4** Delegation and accuracy | H10 gains: over-delegation at 2–3× the equilibrium rate, underperformance against universal voting, and overestimation of experts; 61% vs 51% agreement; Gini rising despite revocation. New **DD44**: abstain rather than delegate on factual questions where the citizen has no view, with the participation trade-off noted in H8. LiquidFeedback row in 2A updated | #11b, #23, #24, #26 |
| **G5** Platform ownership | New Part 8 subsection "Platform ownership and party integrity" (own code, member data and list; vendor-failure and portability plan; Demoex's 2004 platform change, with the reported bankruptcy Unverified; Five Star losing Rousseau in Apr 2021). Also a Part 6 Important item | #28, #39 |
| **G6** Party hijack | Minimum charter and protected name (Flux WA rebranded as "Liberals for Climate"), in Part 8 and Part 6 | #29 |
| **G7** Demoex mechanisms | Precedent paragraph under Compliance enforcement (statistical distribution contract; 1–5 agenda filter above 3.00). Turned into **P1, P2**. Added that no compliance rate was published and a pilot should publish mandate-vs-vote logs | #15, #20, #21 |
| **G8** Europe vs. US | Continental Europe bullet: digital-participation parties reached national power only under European PR (Five Star in the Conte governments; the Czech Pirates as a junior partner with three ministries, 2021–24), and neither bound MPs. Municipalities and PR parliaments are described as more accessible entry points for a party breakthrough, not for binding mandates. The author's US-first view is presented and rated **Contested**, with the Commission-election facts. A Five Star / Czech Pirates row was added to 2A | #37, #38 |
| **G9** LLM-era cases | 2A rows for the Synthetic Party (about 20,000 voter declarations needed; 11 as of 14 Oct 2022; final count Unverified; art project) and Diella (cabinet title for tenders; challenged as unconstitutional; PM responsible under Art. 2 of the decree; the 2026 Constitutional Court ruling keeps accountability with institutions). Diella also added to Limitation 1 and Part 2B | #35, #36 |
| **G10** Concentration metrics | Stage 0 now publishes the top-10-delegate share with a review trigger, match scores, and a Gölz-style simulation before v0.2. H10 adds super-voter restraint (0.34, the authors' interpretation, Partly). Turned into **P3–P5** | #11c, #25, #27 |
| **G11** Smaller fixes | #13: test design added to H13. #11a: H10 now says no study compares delegation with elected representatives (Unverified), plus the parliament-vs-LiquidFeedback (38 of 13,836) comparison. #5: already handled. #18: the 2016 primary passage is not restored | #5, #11a, #13, #18 |
| Rating changes | 11a is labeled Unverified, 11c Partly, and 19 Supported where the claims appear (H10, 2A, Part 8) | #11a, #11c, #19 |

## Design proposals (labeled as proposals, not decisions; Part 5)

| Proposal | Audit row |
|---|---|
| P1 Split votes by member results (Demoex) | #20 |
| P2 1–5 agenda filter (>3.00) | #21 |
| P3 Delegate match score | #9, #11c, #24 |
| P4 Public top-10 concentration metric with review trigger | #11c |
| P5 Spread delegation across several delegates (Gölz et al.), weight cap as alternative; simulate before v0.2 | #11c, #27 |
| P6 Opt-in delegation per policy area, default to the citizen's own values, public delegate positions | #11a (agreed in the audit) |
| DD44 Abstain on factual questions (a decision, per G4) | #11b, #26 |

## Other changes

- **Nonpartisan separation.** A Preface "Independence" note says the research and tool are nonpartisan and the project neither organizes nor promotes the Avatar Party. Part 8 opens with a matching note. The paper says "nonpartisan" rather than naming a tax status.
- **Part 7 heading.** The COVID heading is now "COVID-19 (thought experiment)" (#14).
- **References.** R25–R38 added from the audit's source list; R39–R47 added from the fact-check. R6 gains the ar5iv link and R7 the AAAI 2018 link. Ratings are attributed in Part 2B to "the project's evidence audit of 4 Nov 2026"; audit row numbers stay out of the paper.

## Finalization (Critic review and fact-check)

| Item | Change | Where |
|---|---|---|
| B1, N9, O1 | "Vivarto went bankrupt in 2004" replaced by "changed voting platforms in 2004" [R39]. The bankruptcy is labeled Unverified, and R30 is noted as returning 404. The unsourced claim that Demoex left its delegation model because of the bankruptcy was removed | 2A, Part 6, Part 8, Appendix B, R30 |
| B2 | Part 9 bullet reworded so it cannot be read as calling the premise a finding | Part 9 |
| N1 | Geraldton: councillor term usually cited as 2015–19; party seat count 2017–19 | 2A, Part 8 |
| N2 + value-setting | Framing B failure modes now name who sets the AI's values (training, fine-tuning, certification, defaults) as the sharpest legitimacy objection. Unless value-setting is democratically accountable (CCAI as one tested route, R15/R16) and reversible, sovereignty moves to model maintainers | Part 2B |
| N3 | Closing note: operational defaults implement Framing A unless a Stage 0 trigger says otherwise. Framing B would require rewriting the "is not" list and the no-view default | Part 2B |
| N4, O4 | "easiest entry points" replaced by "more accessible entry points under PR, if the goal is a party breakthrough rather than binding mandates (Contested relative to the author's US-first view)" | Part 8 |
| N5, O2 | $2,000 marked as a secondary figure, not re-checked | 2A, Part 8 |
| N6 | P2 now cites R20 and R29 | Part 5 |
| N7 | Part 6: "Owners for each Serious item remain unassigned; Stage 0 should name them" | Part 6 |
| N8 | Changelog rewritten in a neutral voice | This file |
| N10, O3 | "Neither failure was technical" replaced by "documented proximate causes were institutional (merger, membership thresholds), not a reported platform outage"; scaling stated as Unsupported | 2A, Part 8 |
| O5 | "AI is already entering government" replaced by "AI has entered at least one executive (Diella; Partly, one case)" | 2A, 2B, Limitation 1 |
| O6, F4 | Five Star "co-led, then led" the Conte governments (secondary, not re-checked against Italian records). Czech Pirates: 10.79% (2017); joint list 15.62% (2021) per volby.cz [R43, R44]; junior partner with 3 ministries; left in 2024 [R35, R45] | 2A, Part 8 |
| F1 | Demoex's end: the merger into Direktdemokraterna diverted resources, the seat was lost in 2014 [R40], and cooperation with other parties failed [R39] | 2A, Part 8 |
| F2 | Flux 2016 Senate 0.15% (AEC) [R41]; Net Party 21,943 votes / 1.11%, 2013 [R42]; R22 updated | 2A, Part 8, R22 |
| F3 | Synthetic Party: ~20,000 declarations needed; 11 as of 14 Oct 2022 (Fortune); final count Unverified | 2A |
| F5 | Diella: PM Rama responsible under Art. 2 of the decree [R46]; Constitutional Court (8 Oct 2026) keeps accountability with institutions [R47]. The earlier "legal responsibility not stated" was removed | 2A, 2B, Limitation 1 |
| F6 | R25 full title and authors; R26 now the NBER Working Paper 30794 itself; R28 full authors and arXiv abstract link | Appendix A |
| Pronouns | The paper and changelog refer only to "the author", never "he" or "his" | Throughout |

## Could not source, or left unverified

- **Vivarto bankruptcy (2004).** Unverified. Only the platform change is documented (demoex.se). The secondary source (R30) returned 404.
- **Demoex's "A failure" blog post.** The exact URL was not recovered. Norbäck's 2014 post-mortem (R40) is used instead.
- **Demoex's ~$2,000 budget.** Secondary only, and labeled as such.
- **Synthetic Party's final declaration count.** Unverified. No official closing tally was found.
- **Five Star and the Conte governments.** Secondary overviews only; not cited against Italian government records.
- **Framing B's alternative sources of legitimacy (performance, consent to oversight, constitutional grant), and the proposed perceived-legitimacy survey.** These are analytical suggestions with no sources. The paper says it does not yet argue them.
- **R34** is Wikipedia, marked secondary.
- **Not included for length:** Flux's 2019 Senate result and the Czech Pirates' 2025 result (both in the fact-check), and the Gazeta Express Diella source.

## Not changed

- The 2016 primary (#18) is not reintroduced.
- Items marked already handled in the gap list are unchanged: #1, #3, #4, #6–#10, #12, #14–#17.
