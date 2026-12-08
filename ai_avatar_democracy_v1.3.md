# AI Avatar Democracy — A White Paper for Discussion

**Version 1.3 — A working proposal for legislative reform through AI-mediated direct democracy**

*v1.2 revises v1.1 after a claims audit of the evidence (41 rows, 4 Nov 2026). The changes are listed in Appendix B and in `CHANGES-v1.2.md`.*

Version 1.3, 11 November 2026

---

## Preface

As a long-run end state, this document proposes replacing the voting function of the lower legislative chamber of representative democracies. In its place, each eligible citizen would have a personal AI Avatar that votes on legislation according to the citizen's delegated preferences.

This is a working document, not a finished design. It names many problems it cannot solve. It is offered for critique and refinement, not for immediate implementation.

**What changed in v1.2.** v1.1 recast the benefits as hypotheses and removed unsourced numbers. v1.2 does three more things. First, it states the author's premise openly and presents two framings of the proposal side by side, without choosing between them (Part 2B). Second, it corrects the record on the mandate-party precedents (Demoex, Flux) and adds new evidence on delegation. Third, it turns several lessons from those cases into labeled design proposals.

**Independence.** The research and any Avatar software are nonpartisan civic tools. Nothing in this paper supports or opposes any candidate or party. The "Avatar Party" in Part 8 is analyzed as one possible route; this project does not organize or promote it.

---

## Part 1: The Problem

Representative democracy in many established democracies faces several structural challenges. Electing better individuals within the existing framework may not solve them:

**The agency problem.** Voters choose representatives every 2–6 years from pre-packaged platform bundles. Once elected, representatives face incentives that can pull away from their voters' interests: campaign donors, party leadership, relationships with lobbyists, and their careers after office. The size of the gap is not measured here.

**The bundling problem.** Voters cannot express preferences on individual issues. They choose between candidate packages that combine positions on dozens of unrelated questions. (Unbundling is also the core motivation of Hidalgo's "augmented democracy" proposal; see Related Work.)

**The attention problem.** Modern legislation is long and technical. In the US Congress, very large omnibus bills are routine rather than exceptional. GovTrack documented a roughly 2,232-page spending bill in 2018 that members had roughly 18–28 hours to read before voting [S1], and The Economist has charted how US spending bills keep getting longer [S2]. Neither citizens nor representatives can realistically keep up.

**The capture problem.** Concentrated interests organize more cheaply than diffuse publics. Whether economic, occupational, ideological, identity-based, or foreign-state, they can shape policy by influencing relatively few decision-makers [S3]. This applies across the spectrum. Influencing the 535 members of the US Congress is plausibly cheaper than influencing 200 million voters directly. There is no measured cost model for that, and mass influence through media is itself cheap.

**The temporal problem.** Major information about candidates often surfaces in the final weeks before an election. That rewards manipulation and manufactured controversy. Decisions made in 30 days bind governance for 4 years.

These problems are not unique to any one country or political tradition. Large cross-national work finds that trust in *representative* institutions (parliaments, governments, parties) has declined in many democracies since around 1990, but the decline is not uniform. Trust in *implementing* institutions, such as the police and civil service, is often stable or rising, and several countries buck the trend [S4]. In the United States, trust in the federal government has been low by historical standards for decades [S5].

---

## Part 2: Core Proposal

### Definitions

- **AI Avatar (or Avatar Politician):** An AI agent that votes on legislation on behalf of one citizen. One per eligible voter.
- **Delegate:** A person, institution, or information source the citizen has told their Avatar to follow on specific issues.
- **Citizen / Principal:** The human voter who configures and oversees their Avatar.
- **Proxy Chamber:** All Avatars taken together, replacing the voting function of the lower legislative chamber (end state only; see "Transition versus end state" below).
- **Endorsement:** An Avatar's signal that a proposed bill should go to the Proxy Chamber for a vote.

### The basic design

Each eligible voter has a personal AI Avatar. The citizen configures it with:

- **Per-issue delegations** ("On fiscal policy, vote according to Senator X's positions; on environmental issues, follow Scientist Y's analysis; on social issues, follow my stated values")
- **Stated values and priorities**
- **Override authority**: the citizen can override their Avatar on any specific vote in real time

When legislation comes to a vote, each Avatar votes according to its principal's delegated preferences. In the end state, the aggregate result replaces the lower chamber's vote on the bill.

In v0.1 the second chamber, executive and judiciary stay as they are.

### Transition versus end state

The end state, a Proxy Chamber replacing the lower chamber's vote, requires constitutional change. The transition works inside existing institutions, in three stages. Progress depends on evidence, not a calendar.

- **Stage 0: Advisory / shadow chamber.** An unofficial, non-binding Avatar Assembly runs in parallel with the real legislature. It predicts how its users would have voted on real bills and publishes the totals next to the actual roll-call result. It follows Hidalgo, needs no change in law, and can fail cheaply.
- **Stage 1: Pledged representatives (public whip).** Candidates run on a pledge to follow Avatar mandates (the Avatar Party, Part 8). The mandate is a published instruction, a whip, not a legal one. Mandates only count when they come from users at or above the published verification tier (Decision 42, Part 8).
- **Stage 2: Formal adoption.** A jurisdiction passes a law or amends its constitution to give a Proxy Chamber formal voting authority. This stage should be attempted only after Stage 0–1 evidence meets published thresholds for preference fidelity, identity integrity, and resistance to concentration (see Part 6 and Related Work).

Safeguards that assume the system already has legal force (e.g., Design Decisions 20 and 32) apply only at Stage 2. During Stages 0–1 those protections do not exist, and that is a real vulnerability (Part 6).

### What this is and isn't

This is **not**:
- AI making policy decisions with no human authorization or oversight
- Under Framing A (Part 2B), replacement of human judgment with machine judgment. It does put a machine interpreter between citizen and vote, treated as disclosed agency (H1). Under Framing B, the author's position, the risk is that judgment drifts to AI as it does more of the work; Part 2B states this openly, and the design keeps decisions with people and AI as a tool
- Removal of human politicians from government in general
- A solution to political polarization, tribal media, or culture war
- A solution to problems in the executive branch and administrative governance

This **is**:
- A reform of the legislative voting process
- A potentially more direct expression of citizen preferences than periodic elections allow, *if* Avatars turn out to be faithful to their principals (an open empirical question)
- An attempt to reduce specific failures of representative government while accepting that others will persist

---

## Part 2A: Related Work

Avatar Democracy draws on real experiments and research. Some of it supports the case, and several findings cut against it. The table summarizes the cases. Hidalgo, the closest relative, is discussed below it. Sources are in Appendix A.

| Case | Domain | What | Key finding | Lesson | Sources |
|---|---|---|---|---|---|
| vTaiwan / Pol.is | Legislative consultation (Taiwan) | Pol.is opinion-mapping plus offline meetings; non-binding | ~26 cases by 2018; ~80% led to decisive government action (e.g., Uber). Later coverage describes a post-2018 stall | Consensus tools fade without a binding hook. Not bill drafting (DD7) | R1, R2; stall: R2, R3 |
| Swiss direct democracy | National referendums and initiatives | Issue votes layered on a representative system | Campaigns and party coalitions shape outcomes [R4]. Turnout is selective and falls with complexity [R5] | Parties and campaigns move rather than disappear (H14) | R4, R5 |
| LiquidFeedback (Pirate Party) | Liquid democracy inside a party | Per-issue revocable delegation to humans | Power-law voting weight. Removing delegations left 84.9% of outcomes unchanged. Delegators had matched their delegates on 61% of prior votes, vs 51% for random pairs. Inequality of received delegations rose despite instant revocation [R6]. In experiments, delegation overshot and underperformed universal voting [R25, R26] | Concentration and trust-based delegation are expected. Revocability alone does not prevent them (H10) | R6–R8, R25, R26 |
| DAOs (Compound, Uniswap, others) | On-chain governance | Token-weighted voting and delegation | ~3–5 voters often cast half the votes [R9]. Participation bases differ: ~5% of tokens cast per proposal [R10]; ~5% of total supply, 34% of delegated tokens [R11]. Apathy enables attacks [R11] | Low participation concentrates power, whoever casts the votes | R9–R11 |
| Habermas Machine | AI-mediated deliberation | AI drafts group statements from private opinions | 5,734 UK participants preferred its statements to human mediators'. It reduced division within groups | Evidence favors AI as mediator, not proxy. We lack a deliberation step (Part 6) | R14 |
| Collective Constitutional AI | Public input into model values | ~1,000 representative US adults drafted principles via Pol.is | Model matched the baseline and showed lower bias on the dimensions tested | Relevant to DD22–26, not to voting on statutes | R15, R16 |
| Silicon sampling | LLM preference simulation | Persona-conditioned LLMs reproduce opinion patterns | Averages are often matched, but variance collapses and inferences are unstable | Individual fidelity is unproven. CIP's framework is a starting point to extend (DD43) | R17, R18, R19 |
| Demoex, Flux, Net Party | Mandate-bound parties | Representatives vote as online members decide | Demoex held a Vallentuna seat 2002–2014 (1.7%, 2.9%, 1.76%), then lost it after merging into Direktdemokraterna [R39, R40]. A Flux councillor held a Geraldton seat (term usually cited as 2015–19) [R21]. Flux: 0.15%, 2016 Senate [R41]. Net Party: 1.11%, Buenos Aires 2013, no seat [R42] | A local mandate seat can be held (Supported). The exits were institutional, and scaling is Unsupported (Part 8) | R20, R21, R39–R42 |
| Five Star Movement; Czech Pirates | Online-participation parties | Online member votes on policy and decisions; neither bound MPs to them | Five Star co-led, then led, the Conte governments (2018–21; secondary overviews, not re-checked against Italian records). Czech Pirates: 10.79% (2017); the joint Pirates–Mayors list won 15.62% (2021) [R43, R44]. Junior partner in Fiala's coalition with 3 ministries; left in 2024 [R35, R45] | A participation brand can win nationally under PR. That is not evidence that mandate binding scales | R35, R36, R43–R45 |
| Synthetic Party (Denmark, 2022) | LLM-era AI-led party | An art project by Computer Lars and MindFuture Foundation | Needed ~20,000 voter declarations; had 11 as of 14 Oct 2022 [R37]; final count Unverified | The only LLM-era party case, and weak evidence (Unsupported) | R37 |
| Diella (Albania, Sep 2025) | AI in the executive | AI given a cabinet title to weigh public tenders | The opposition challenged it as unconstitutional. PM Rama is responsible under Art. 2 of the decree [R46]. In 2026 the Constitutional Court kept accountability with public institutions [R47] | AI has entered at least one executive, a route the Avatar chamber does not cover (Limitation 1). One case (Partly) | R38, R46, R47 |
| Estonia | National e-government | eID, X-Road, i-Voting since 2005 | 51% of 2023 parliamentary votes were cast online | Identity infrastructure is solvable. This says nothing about Avatars | R23, R24 |

### Engagement with Hidalgo

César Hidalgo's augmented democracy uses digital twins to let people "participate directly in a large volume of democratic decisions" [R12]. His diagnosis matches ours: the bottleneck is "the limited time and cognitive bandwidth of people," not communication. Gudiño, Grandi and Hidalgo found that fine-tuned language models predicted individual Brazilian participants' policy choices better than a left/right bundling rule [R13].

Hidalgo argues explicitly against our end state. His "proposal is not to replace our current democracy." Experimental systems should be "by definition, unofficial, meaning that the decisions made by the agent would not be enforceable and have no bearing on official policy." The idea "is never to offload the democratic process to a senate of digital twins." In 2019 he judged that "our technology is not yet ready for creating competent digital twins," and he recommended open protocols over platforms [R12].

We accept most of this:
- Binding deployment without non-binding evidence would be reckless. A Hidalgo-style advisory chamber is therefore the mandatory first stage (Stage 0), and any binding authority requires published evidence thresholds to be met first.
- Building on protocols rather than platforms is the strongest available answer to concentration in clouds and certifiers (Design Decision 40).
- We do not accept that non-binding status must be permanent. Hidalgo describes a "dial" that can turn from almost no decisions to most of them [R12]. The burden of proof for turning it is ours, and nothing here meets it yet.

---

## Part 2B: The Premise and Two Framings

### The author's premise (not a finding)

The author starts from a premise: AI will take over a growing share of governing work, because humans are too slow for the volume and speed of modern decisions, and whoever recognizes this early gains an advantage. This is a forecast, not evidence, and it is rated **Unverified**. (Ratings in this part and elsewhere in v1.2, from Supported to Unverified, come from the project's evidence audit of 4 Nov 2026.) There is one partial signal. In September 2025 Albania gave an AI system, "Diella," a cabinet title and the task of weighing public tenders, and the opposition called the move unconstitutional [R38]. No legislature has handed its votes to AI.

Given that premise, there are two ways to frame what Avatar Democracy is for. They need different defenses. This paper sets out both, defends each one, and does not choose between them. The table below shows where the design would change under Framing B.

### Framing A: Avatars carry out each citizen's will

*The claim.* Each Avatar carries out its own citizen's stated values and chosen delegations. Legitimacy flows from citizens through a disclosed agency relationship (H1). AI does the reading and the bookkeeping, and the judgment stays with the citizen.

*Defense.* It keeps authority with the governed while solving the attention problem (Part 1). Hidalgo locates the bottleneck in "the limited time and cognitive bandwidth of people" [R12]. Fine-tuned LLMs predicted individuals' unbundled policy choices better than a left/right rule (Partly supported) [R13]. Mechanisms for binding a representative to members' votes have worked locally. A Demoex representative was contracted to vote the members' distribution and held a seat for years (Supported) [R20, R29].

*Failure modes.* Fidelity. Silicon-sampling studies show averages being matched while variance collapses [R17, R18]. Delegation also tends to reflect trust rather than shared views. On LiquidFeedback, delegators had agreed with their delegates on only 61% of earlier votes, against 51% for random pairs [R6]. In experiments, delegating to supposed experts underperformed universal voting [R25, R26]. Finally, if review rates fall as the volume of votes grows, Framing A can drift into the AI-decides outcome Framing B warns about without anyone saying so.

*Evidence balance.* Supported: local mandate seats and vote-splitting. Partly supported: preference prediction. Contradicted: delegation improving accuracy, and delegation following shared views.

### Framing B: As AI does more of the work, people risk drifting into letting it decide

*The claim (the author's position).* As AI takes over more governing work, there is a real risk that people stop using it as a digital tool and start relying on it to make decisions for them. The author compares the end point to a monarch in a parliamentary system: still present, but no longer the one deciding. The design task is to see that drift coming and build the system so people keep the decisions and AI stays a tool. It is rated **Unverified**.

*Defense.* The framing is candid about where current trends could lead. If AI takes over more of the work, a design that simply assumes citizens will keep reviewing every vote may not match what actually happens. The human bottleneck is already visible: legislators vote on bills of 2,000+ pages after 18–28 hours [S1], and Hidalgo's case for digital twins rests on the same limited bandwidth [R12]. Under that pressure, people can hand decisions to AI gradually, without anyone choosing to. AI has already entered at least one executive (Diella; Partly, one case) [R38]. Naming the drift early lets the design counter it on purpose: keep the decision with the citizen, make review cheap and routine, and keep override, audit and recall powers real and in use. On this view, the important design work is making sure AI stays a tool that serves people's decisions rather than making them.

*Failure modes.* If the drift is not stopped, the legitimacy argument breaks. In parliamentary monarchies the crown became ceremonial because power moved to an elected parliament, that is, to citizens. If citizens themselves become the ceremonial layer, authority no longer rests on them, and nothing in this design replaces it. The safeguards can also fail quietly: review and override rights that exist on paper but are rarely used do not keep decisions with people. *Who sets the AI's values* is the sharpest form of this risk. Once people rely on AI to decide, the value judgments that decide outcomes sit with whoever trains, fine-tunes, certifies, and sets the defaults of the models. They do not sit with any citizen's configuration. A citizen who can only veto outputs never chooses the values that produced them. Unless value-setting is itself made democratically accountable (public-input constitutions such as CCAI are one tested route [R15, R16]) and oversight can actually reverse those choices, sovereignty moves from citizens to model maintainers. Maintainer governance (DD32–40) is therefore a core safeguard against the drift, not a side issue. Diella points to one partial answer on accountability. The decree makes the prime minister responsible, and the Constitutional Court kept accountability with public institutions [R46, R47]. That is a human accountability layer, but it is not citizen value-setting.

*Evidence balance.* The premise is Unverified. Executive adoption is Partly supported, from one case. The only party from the LLM era with an AI at its head, Denmark's Synthetic Party, had 11 of the 20,000 signatures it needed (Unsupported; an art project) [R37].

### Where the design differs

| Design question | Framing A (citizen will) | Framing B (guarding against drift: people decide, AI stays a tool) |
|---|---|---|
| Source of legitimacy | Disclosed agency from each citizen (H1) | Stays with citizens only if the drift is stopped; lost if citizens become the ceremonial layer |
| Citizen has no stated view | Avatar abstains or asks (DD41, DD44) | Treated as a drift warning: the citizen is asked to decide, rather than AI deciding by default |
| Main benchmark | Avatar–citizen agreement (DD43) | Whether people still decide: review and override rates over time |
| Role of override | Core right, used often | Main safeguard against drift, kept cheap and in routine use |
| Maintainer governance | One important safeguard | A core safeguard against drift (who sets the AI's values) |
| Part 2 "is not" list | "Not replacement of human judgment" holds | Holds, and is what the design defends |

### What evidence would decide between them

Stage 0 can produce most of the evidence that would decide this.

- **Review and override rates over time.** If citizens keep reviewing and correcting their Avatars as the volume of votes grows, Framing A is workable. If engagement collapses into rubber-stamping, the system has drifted into the AI-decides outcome Framing B warns about.
- **Measured agreement between Avatars and citizens** (DD43). High individual fidelity supports A. Persistent low fidelity weakens A's legitimacy claim.
- **Perceived legitimacy.** Do citizens accept an outcome as theirs when it is labeled "your Avatar executed your stated values," compared with "AI decided, and you could have vetoed it"? This is untested, and we propose it as a Stage 0 survey.
- **How executive AI cases resolve legally.** Cases such as Diella, and whether any legislature ever delegates votes to AI.

Operational defaults in Parts 3, 5, and 8 implement Framing A unless a Stage 0 evidence trigger says otherwise. Framing B keeps the "is not" list as it stands and adds safeguards against drift on top: tracking review and override rates, and asking the citizen to decide when they have no stated view.

---

## Part 3: Expected Benefits (Hypotheses)

None of these benefits has been observed in a deployed system. Each one is a hypothesis, given with its basis (**logic**, **analogy**, or **needs evidence**) and, where possible, a test. All are subject to the narrower claim in Part 9. The numbering follows earlier versions.

**H1. Legitimacy through disclosed agency.** *Hypothesis:* An Avatar vote can carry democratic legitimacy as **disclosed agency**. The citizen chose the configuration, can see what the Avatar did, and can easily override it. The chain of authorization is transparent rather than fictional, as it arguably is with a representative elected on a bundle of positions. *Qualification:* This is **not** the same as a referendum ballot. An unreviewed auto-vote, approximated from delegates and values, carries less moral weight than a ballot cast in person. *Basis:* logic (a normative argument). *Test:* in Stage 0, measure how often citizens review, override, or reject their Avatar's votes, and whether they see those votes as their own. This is Framing A's legitimacy claim. Under Framing B it holds only as long as people keep deciding; drift away from review would erode it (Part 2B).

**H2. Equal national vote weight.** *Hypothesis:* One citizen, one Avatar, one vote removes gerrymandering and district-based distortion in the chamber it applies to. *Qualification:* This trades geographic federalism for population equality. Many constitutions deliberately weight territory to protect regional minorities, so this is a regime choice, not a free upgrade. *Basis:* logic; desirability contested.

**H3. Spread-out resistance to lobbying (conditional).** *Hypothesis:* Suppose Avatars really do run on diverse clients and models, controlled by many households and providers. Then classic targeted capture (bribery, revolving doors, privileged access) becomes much harder than capturing a small legislature. *Qualification:* This holds only if that diverse deployment actually happens (Design Decisions 34, 38–40). The market may default to a few cloud apps instead. The claim also fails against mass influence, model bias, and prompt injection, none of which needs each Avatar corrupted. Evidence from liquid democracy and DAOs shows power concentrating quickly when participation is low (Related Work). *Basis:* analogy (concentrated-interest theory [S3]); needs evidence. *Test:* in Stages 0–1, measure provider concentration, delegate concentration, and the reach of influence operations.

**H4. More bill text actually processed.** *Hypothesis:* Avatars can process far more bill text than legislators usually read, including long omnibus bills, and can flag provisions for citizens. *Qualification:* Whether they process it *faithfully* is an open engineering problem (Part 6). *Basis:* logic plus the current ability of models to handle long documents; needs evidence. *Test:* red-team benchmarks using real bills with planted provisions and injection attempts.

**H5. Affordable cost (unknown).** *Hypothesis:* The infrastructure may be affordable relative to national budgets. *Qualification:* No cost estimate exists. An earlier "tens of billions" figure had no model behind it and has been **withdrawn**. For scale, US federal outlays were $7.010 trillion in fiscal year 2025 [S6]. A real estimate must model inference, identity, audits, security and liability. *Basis:* needs evidence.

**H6. Auditability.** *Hypothesis:* Every Avatar vote can be logged and verified. *Qualification:* Publicly attributing each vote to a named citizen conflicts with the secret ballot and creates risks of coercion and blackmail (Part 6). The design goal is votes that the public can *verify but not attribute*. Whether that can be done at scale is unverified. *Basis:* logic; needs design work.

**H7. Step-by-step deployment.** *Hypothesis:* The system can be tested in parallel or in a limited form, expanded if it works, and rolled back if it doesn't. The staged path in Part 2 makes this concrete. *Basis:* logic. Hidalgo's proposal for experimental systems is a direct precedent for Stage 0 [R12].

**H8. Fewer barriers to participation.** *Hypothesis:* Once configured, an Avatar lowers the time cost of taking part in many decisions. That could reduce the under-representation of citizens whose lives leave no room for constant political engagement. *Supporting context:* participation in direct digital democracy platforms has been very low; Hidalgo cites Decide Madrid and Senador Virtual [R12]. *Qualification:* Setup and oversight are not free. Configuration skill is unequal, and low-attention delegation can slide into rubber-stamping (Part 6). *Basis:* logic; needs evidence. *Test:* in Stage 0, compare the demographics of people who actively configure and override their Avatars with those of the electorate. *(v1.2)* DD44 (abstain on factual questions where the citizen has no stated view) lowers participation, which works against this hypothesis.

**H9. (Moved to Part 4 as Limitation 8.)**

**H10. Revocable delegation.** *Hypothesis:* Citizens can withdraw a delegation instantly, unlike fixed electoral terms or permanent bureaucratic tenure. That gives them faster recourse when a delegate loses their trust. *Qualification:* Revocability alone does not prevent concentration. In LiquidFeedback, delegation produced a few super-voters with very large weight (a power-law distribution) [R6]. Formal analyses find that delegation need not improve outcomes compared with direct voting [R7, R8]. Delegates who win large audiences can themselves be captured. *Basis:* logic. Evidence from human liquid democracy ranges from contested to negative. *Test:* in Stage 0, measure delegate concentration (for example, how many delegates control a majority of the delegated weight) and how quickly citizens revoke delegations. *(v1.2) Further evidence:*
- In experiments, delegation ran at two to three times the equilibrium rate and underperformed universal majority voting. Subjects overestimated how accurate the experts were (Contradicted that delegation improves accuracy) [R25, R26].
- On LiquidFeedback, delegators had matched their delegates on only 61% of prior votes, against 51% for random pairs. Delegation reflected trust more than shared views [R6].
- Inequality of received delegations (Gini) rose despite instant revocation (Contradicted that revocability alone prevents concentration) [R6].
- Super-voters used only about a third of their potential to reverse results (0.34). The authors attribute this to public voting and recall risk, which is an interpretation, not a causal test (Partly) [R6].
- No study compares delegation directly with elected representatives (Unverified). A parliament is the extreme case of concentration: a few hundred people hold every vote for a term. On LiquidFeedback, 38 of 13,836 users held more than 100 delegations, all revocable [R6].
- Transfer delegation creates correlated votes counted as if independent [R27]. Fifty million Avatars following one delegate are 50 million ballots carrying one judgment.

See DD44 and Proposals P3–P5.

**H11. Per-section voting.** *Hypothesis:* If each section must pass on its own, "Christmas tree" bundling becomes more costly. *Qualification:* This does not *eliminate* strategic packaging. Drafters can rename, nest, or cross-reference provisions, and the second chamber or the executive can bundle them again. Losing logrolling can also block package deals that benefit everyone (see the gridlock risk in Part 6). The closest analogue, line-item vetoes in US states, has not shown reliable long-run reductions in spending [S7, S8]. *Basis:* logic; needs evidence.

**H12. Pressure on remaining institutions (direction uncertain).** Transparent Avatar voting could build pressure to reform the second chamber, or provoke it to shut the experiment down. *Basis:* speculation.

**H13. Less leverage for election-timed information (open question).** *Hypothesis:* A continuous system holds thousands of legislative votes, so any single information event may have less leverage than one that lands just before a single high-stakes election. That could weaken incentives to time, suppress, or manufacture disclosures around elections. *Qualification:* No empirical study supports this causal claim; it is unverified. Control over concentrated media and delegate channels may become *more* valuable in a continuous system, not less. *Basis:* speculation; needs evidence. *Test (v1.2):* if votes are frequent, as with Swiss referendums, late-campaign scandal and disinformation activity should be less concentrated in the final weeks than before candidate elections. Possible data include fact-checking archives, the timing of ad spending, and platform takedown reports; whether these data are available has not been checked.

**H14. Fewer coordination points centered on politicians (speculative).** *Hypothesis:* Taking legislators out of the chamber's vote removes one point around which parties coordinate their cues. *Qualification:* The Swiss evidence suggests parties and campaigns shift their effort to issue votes rather than disappearing [R4]. *Basis:* speculation; needs evidence.

**H15. Less performative voting (speculative).** Private configuration may yield slightly more honest votes than public performance of identity. Any effect is likely modest, and it conflicts with public configurations (H6).

**H16. (Withdrawn.)** The bootstrap *is* a party apparatus, so "party-capture resistance" does not hold. See Limitation 9 and Part 6.

---

## Part 4: Honest Limitations

The system does **not** solve, and should not be claimed to solve, the following:

**1. Administrative and executive governance.** Much consequential government action never passes through a legislature: regulatory rulemaking, agency grants, executive orders, carrying out foreign policy, military decisions. The Avatar system has no leverage over any of it. Examples include drug approvals, defense procurement, central-bank operations and science-agency grants. *(v1.2)* AI has entered at least one executive this way: Albania's "Diella" weighs public tenders, under the prime minister's responsibility [R38, R46].

**2. Tribal polarization among citizens.** Citizens still form tribal identities, follow tribal media, and choose their delegates along tribal lines. Polarization moves; it does not go away.

**3. Influencers and audience capture.** Citizens may delegate en masse to high-reach figures across the spectrum: podcast hosts, prime-time broadcasters, and religious, union, and community leaders. Influence could then concentrate in people who win audiences rather than people who win elections. Evidence from liquid democracy suggests this concentration is likely, not just possible [R6].

**4. Funding loops between interest groups and policy.** The mechanism changes, from donations in exchange for policy to endorsements in exchange for policy. The loop between organized interests and policy outcomes remains.

**5. Underlying scientific and factual uncertainty.** The system does not make hard policy questions easier. It changes who decides, not what is true.

**6. Quality of public discourse.** The system does not directly address media polarization, social media dynamics, or other problems in the information ecosystem. It also has no built-in step for deliberation (compare the Habermas Machine in Related Work).

**7. Who counts as "us."** Non-voters, minors, and future generations are no more represented in Avatar voting than in current systems.

**8. No improvement in crisis response**. Executive branches already make most crisis decisions, often bypassing legislatures, and the Avatar system inherits this. The design tries not to make it worse, but that is a constraint, not a benefit.

**9. Party-shaped power moves rather than disappears**. During the bootstrap, the Avatar Party is itself a party, with recruiters, brand managers, and enforcers. Afterwards, power sits with the defaults in client software, verification providers, certifiers, and large delegates. All of them are targets for capture.

The honest case for the Avatar system is "possibly a better legislative process within an otherwise unchanged political environment," not "a cure for democratic dysfunction."

---

## Part 5: Design Decisions

Numbering is stable across versions. Later additions are marked *(v1.1)* or *(v1.2)*.

### Avatar configuration

1. The Avatar layer separates the citizen from the underlying foundation model. Avatars are configured with specific delegations and stated values. They do not answer policy questions with raw foundation-model output.
2. Delegation chains can be set per issue, so citizens can trust different sources for different domains.
3. Citizens can override their Avatar on any specific vote in real time.
4. Changes to preferences are rate-limited asymmetrically. Adding a new delegation involves a cooling-off period of at least a week; revoking trust takes effect immediately. The system is slow to grant authority and quick to withdraw it.
5. Every vote carries equal weight, regardless of how engaged the citizen has been recently. Engagement weighting was rejected as favoring activists.

### Bill lifecycle

6. Open proposal rights. Any verified citizen can propose a bill, and senators and the executive can also sponsor bills. *(v1.1)* To limit flooding, proposals are rate-limited per verified identity. A proposal needs a small number of co-sponsors or a refundable deposit before it enters the endorsement pool. Exact parameters are still open.
7. GitHub-style versioned drafting. Bills are drafted in open, editable repositories and stay publicly visible throughout the process. *(v1.1)* This is inspired by vTaiwan's consultation experiments. vTaiwan is a non-binding consultation process, not versioned bill drafting (Related Work).
8. Endorsement thresholds are tiered by the scope of the bill: roughly 50,000 endorsements for ordinary legislation, 500,000 for major reforms, and 5,000,000 for constitutional-level changes. (Illustrative, scaled to population.)
9. A mandatory cooling-off period of 2–4 weeks separates draft freeze from the proxy vote.
10. An optional structured review filter. Bills can opt into formal review, and citizens can configure their Avatars to vote only on bills that completed it.
11. Every bill is voted on section by section. Each section must meet the passage threshold on its own for the bill to pass. *(v1.1)* Sections may declare explicit dependencies ("this section takes effect only if section N passes"), so that packages that only work together can be voted on together.
12. Path to final passage: Proxy Chamber vote → second chamber review → executive signature. The last two steps stay as they are in v0.1.

### Endorsement mechanics

13. Hybrid endorsement model. Avatars can endorse bills on the citizen's behalf, based on their configuration. Citizens are notified and have 24 hours to revoke. Citizens can switch to manual or fully automatic. *(v1.1)* Review rates are published, because notification fatigue can turn this into unreviewed automation (Part 6).
14. Identity verification through eID. Each Avatar is bound to a verified citizen. This is needed to resist fake accounts (Sybil attacks) and involves privacy trade-offs that must be addressed.
15. Endorsement transparency. Endorsement patterns are publicly visible and analyzed for coordinated or suspicious activity. *(v1.1)* Publish in aggregate or pseudonymous form where possible, to limit coercion (Part 6).
16. Random sample verification. The system contacts a random subset of endorsers to confirm their endorsements are genuine.
17. Detection of bots and anomalies in endorsement patterns.

### Audit and oversight

18. Public, standardized audit logs that researchers, journalists, and citizens can access. *(v1.1)* Logs should be tamper-evident and verifiable without being publicly attributable to individual citizens.
19. Independent, competing AI summary services write neutral plain-language summaries of every bill and flag hidden provisions. These services are part of the audit infrastructure, not a central authority. *(v1.1)* Summaries must quote and link the bill text they rely on, so claims about provisions can be checked against the source.

### System governance

20. Once the system is established, dismantling it requires a supermajority of roughly two-thirds of Avatars, similar to the thresholds for constitutional amendments. *(v1.1)* This applies only at Stage 2 (formal adoption). Stages 0–1 have no such protection.
21. Open-source foundation models with public weights. This is necessary for trust but not sufficient.

### Capture defenses

22. Training-data provenance must be disclosed for any approved model.
23. Approved models must use diverse training corpora, not just be different models trained on the same data.
24. RLHF must be disclosed, including labeler demographics and instructions.
25. Citizens can choose among independently RLHF-trained model variants.
26. Continuous, independent red-teaming of political reasoning, with published results.
27. Prompt-injection defenses: sandboxed processing, and standardized bill formats that are treated as data.
28. Each bill is processed by multiple model architectures.
29. Delegates are authenticated, and delegate drift is flagged to citizens.
30. *(Merged into 29.)*
31. Anomaly detection on Avatar reasoning at scale.

### Maintainer governance (layered defense)

32. **Constitutional authority** once formally adopted (Stage 2), with a supermajority needed for fundamental changes. This does not protect Stages 0–1.
33. **Independent oversight body with multiple stakeholders.** Members come from executive appointment, legislative selection, sortition from technical and civil-society pools, and limited international observation. Terms are fixed, staggered and non-renewable (e.g., 9 years). The body only certifies or decertifies models (see DD38).
34. **Competing implementations**, from open-source consortia, commercial providers, government labs and international providers, chosen by citizens. Which international providers are eligible is an open question.
35. **Transparency infrastructure** (22–26).
36. **Cryptographic guarantees:** reproducible builds, multi-party signing, threshold deployment, and public change ledgers. These protect build integrity, not the legitimacy of the certifier's decisions.
37. **Citizen-level defenses:** multiple Avatars from different providers, self-audit, instant switching, and override.

### Added in v1.1

38. **More than one certifier.** At least two independent certifiers, with rules for recognizing each other's decisions. Decertification by one certifier should not remove a model from use on its own; it should trigger a public notice and a review.
39. **The right to vote never depends on a vendor.** A citizen can always vote directly, or through an uncertified open-weights client that is labeled as such, without losing their vote. Certification affects defaults and labels, not the right to take part.
40. **Protocol, not platform.** Avatars and personal preference data are built on open protocols, in the spirit of Hidalgo's recommendation for personal data stores [R12]. No single cloud is the default, and published limits cap any one provider's share of active Avatars.
41. **Delegation only where grounded.** An Avatar may follow a delegate on a section only if the delegate has published positions that cover it. Otherwise it abstains or asks the citizen. It must never guess a public figure's views from a model's training data.
42. **Political weight depends on the published verification tier.** Until a published verification tier is met (eID-grade binding is the default bar; whether weaker methods can qualify is an open question), Avatar tallies are civic signals only. They do not create voting obligations for candidates or feed compliance scores (Part 8).
43. **Fidelity benchmarks before authority.** Before any Stage 2 authority is granted, Avatars must pass group and individual fidelity benchmarks: accuracy against citizens' own choices, preserved variation in views, and representativeness across groups. No such benchmark for individual Avatars exists yet; one starting point is to extend CIP's Digital Twin Evaluation Framework [R19] from group-level digital twins to individual Avatar fidelity. Results are published for each provider.
44. **Abstain rather than delegate on factual questions** *(v1.2)*. On questions with a correct answer where the citizen has no stated view, the Avatar abstains instead of following a delegate. Value questions are excluded. The trade-off is lower participation (H8). Evidence: delegation underperformed universal voting in experiments [R25, R26]; partial abstention performs well in theory [R27]; local delegation cannot guarantee beating direct voting [R7].

### Proposals under consideration (v1.2; not yet decisions)

These come from the evidence audit. Each needs simulation or a pilot before it is adopted.

- **P1. Split votes in proportion to member results** (Stage 1). Demoex's representative was under contract to vote by "statistical distribution". With 5 mandates and 60% support, 3 vote yes. A blank vote is cast when the split cannot be represented (Supported, one case) [R20].
- **P2. Agenda filter from 1–5 ratings.** Demoex members rated each council agenda item from 1 to 5, and only items averaging above 3.00 went to debate and a vote (Supported, one case) [R20, R29]. Proposed as the v0.1 agenda filter.
- **P3. Delegate match score.** Show each citizen how often their delegate's votes match the citizen's own stated positions [R6].
- **P4. Public concentration metric.** Publish the share of all votes that follow the top 10 delegates, with a review triggered above a threshold [R6].
- **P5. Spread each delegation across several delegates.** Citizens name several acceptable delegates; the system minimizes the heaviest delegate's weight (Gölz et al.). This is an algorithmic result, not field-tested (Partly); it should be simulated before v0.2. A hard cap on delegate weight is the alternative [R28].
- **P6. Opt-in delegation.** Delegation is opt-in for each policy area. Every Avatar defaults to the citizen's own stated values, and delegates' positions are public. This was agreed in the audit.

---

## Part 6: Live Problems Requiring Further Work

### Serious problems

**Maintainer governance under sustained capture pressure.** The layered defense (decisions 32–40) raises the bar for capture but does not eliminate it. Several risks remain: slow capture spread across many actors and many years, consensus capture in which every approved provider shares the same blind spots, and citizen apathy weakening oversight.

**Concentration in certifiers, clouds, and app stores (new).** Whoever certifies models effectively decides who can vote through an Avatar. Our position: requirements for *security* (build integrity, signing, audit) should meet the standard for critical infrastructure. *Control* over which Avatars may run must stay in many hands (Decisions 38–40). We have not shown that this combination is stable, and until we do, H3 stays conditional.

**Preference fidelity (new).** The whole proposal assumes that an Avatar votes the way its principal would. Silicon-sampling research shows that language models can reproduce average opinion patterns while collapsing the variation in views and producing unstable conclusions [R17, R18]. Errors that cancel on average can still misrepresent individuals and minorities. This has never been tested on individual citizens voting on real legislation.

**Correlated AI errors across the population on novel issues.** Legislatures fail in scattered, visible ways. Avatars facing a novel issue with similar models might fail in concentrated, invisible ways. Revocability may allow some self-correction over a few weeks, but the size of this risk is unknown.

**Human legislators cannot be bound during the bootstrap (new).** In Stage 1, enforcement is only political, reputational, and brand-based (Part 8). Soft enforcement is weakest when the stakes are highest. No legal doctrine today binds a representative to outside instructions, and many constitutions protect a representative's free mandate. Compliance is an empirical unknown.

**Coerced configuration and exposure of preference data (new).** Households, employers, parties or states may pressure citizens over their Avatar configuration, or check it. A secret ballot protects against that; an inspectable configuration does not. A breach could expose millions of political profiles. Decisions 15 and 18 reduce attribution, but the core tension between auditability and secrecy is unresolved.

**Resistance to fake accounts and astroturfing in endorsements.** Identity verification, transparency, sampling, and anomaly detection are partial solutions that need serious engineering investment. The problem is most acute in Stages 0–1, where verification is weak (Part 8).

**Adversarial bill flooding.** Hostile actors could flood the system with bills. AI summary services, per-section voting, and proposal rate limits (Decision 6) defend against this in part.

**Capture of foundation models (several routes).** Provider corruption, RLHF bias, prompt injection, training data poisoning, and manipulation of delegates are all real routes of attack with only partial defenses. The capture defenses (22–31) address them but require extensive, ongoing engineering. A related failure is an Avatar inferring a delegate's views from training data (Decision 41).

**Gridlock from per-section voting, and removal of majoritarian filters (new).** Per-section voting (H11) may block package deals that only work as a whole, which could leave large omnibus legislation more stuck than bundling ever did. Removing geographic weighting (H2) removes deliberate minority protections, and we have not yet analyzed how minorities would be protected against a national majority.

**Collusion during the bootstrap (new).** Before Decisions 32–40 exist, a small group controls defaults, recruitment, and the mandate feed: the Avatar Party leadership plus early model, client, and verification vendors. This is the most valuable window for capture, and the least protected.

### Important problems

Carried over: foundation model bias (mitigated, not eliminated); volatility cascades when Avatars react to the same news at once (partly mitigated); dependence on the information ecosystem for oversight; detailed design of the audit layer; exit conditions for v0.1; and the privacy trade-offs of eID verification. Delegate concentration remains, now with liquid-democracy and DAO evidence.

Added in v1.1–v1.2:

- **Notification fatigue leading to rubber-stamping.** In practice, the notify-with-revocation default (Decision 13) may become fully automatic politics.
- **Foreign influence through mass delegation.** Foreign states or networks can build up or co-opt high-reach delegates and steer large blocs of delegated votes without touching a single Avatar.
- **Outputs blocked during the transition.** During the move from Stage 1 to Stage 2, the second chamber, the courts, or the executive may block or nullify Proxy Chamber outputs for strategic reasons.
- **Legal liability and gaps in accountability.** When an Avatar-driven vote causes harm, it is unclear who is responsible: the citizen, the delegate, the model provider, or the certifier.
- **Configuration effort and the digital divide.** Configuring and overseeing an Avatar well takes unequally distributed skill and time.
- **No deliberation step.** The system adds up preferences but does nothing to form them. The best recent evidence for AI in democracy concerns mediated deliberation [R14], which this design lacks.
- **Vendor and platform dependency** *(v1.2)*. When a party or citizen platform depends on a single vendor or a separate organization, that is a single point of failure. Demoex changed voting platforms in 2004 [R39]. A vendor bankruptcy reported in secondary party history is Unverified [R30]. Five Star lost its Rousseau platform in April 2021 [R36] (Part 8).
- **Hijack of a party with no platform** *(v1.2)*. A party whose only policy is the mandate can be taken over or rebranded, as Flux's last state registration was [R33] (Part 8).
- **Framing drift** *(v1.2)*. If review and override rates fall, a Framing A system drifts into the AI-decides outcome Framing B warns about without anyone acknowledging it (Part 2B). Stage 0 should track this.

Owners for each Serious item remain unassigned; Stage 0 should name them.

### Open design questions

- Emergency vote path: letting genuinely time-sensitive issues skip the cooling-off period without it becoming a self-declared emergency power.
- Detecting conflicts between bills.
- Geographic or community-level Proxy Chambers for local issues.
- Stage-gate thresholds: what measured fidelity, identity integrity, and concentration levels should be required before Stage 2?
- Which international providers should be eligible (Decision 34)?

---

## Part 7: Scenario Notes (Speculative, Not Empirical Findings)

*These are armchair thought experiments, with no simulation, data, or formal protocol. They generate questions, not evidence.*

### COVID-19 (thought experiment)

Considering only the legislative side of the 2020– response, and judging no bill, emergency spending packages could have been voted on section by section, and emergency authority could have gone through an explicit legislative vote. Whether that would have led to better outcomes or only slower ones is unknown. Executive decisions, polarization and scientific uncertainty would be unaffected. **Net assessment:** unknown. Two mechanisms are worth testing: per-section voting under time pressure, and correlated Avatar responses to fast-changing guidance.

### Foundation model capture (threat walkthrough)

Routes of attack: training-data poisoning, RLHF and fine-tuning bias, prompt injection, manipulation of delegates, provider corruption, certifier capture, cloud concentration, and delegate guessing (Part 6). **Net assessment:** there are partial defenses against most routes and full defenses against none. Capture is the central design challenge. Security should meet critical-infrastructure standards while control stays decentralized (H3, DD38–40); whether that balance holds is open.

### Walkthroughs still to do

- Adversarial bill flooding
- Volatility
- AI safety regulation
- Coerced configuration
- A measurement protocol for Stage 0: what an advisory chamber should measure, and for how long

---

## Part 8: Bootstrap Path

*This part analyzes a party route. The nonpartisan research and tool described elsewhere neither organize nor endorse any party.*

No single act can bring about the end state. Any transition path has to deal with:

- Constitutional barriers. These are especially severe in the United States, where amendments are nearly impossible.
- Political incentives. Politicians have no reason to vote themselves out of a job.
- Missing technical and institutional infrastructure. Many countries have no eID system, and nowhere are there certifying bodies, approved models, or software.

### Stage 0 first: the advisory chamber

Before any candidate is bound, run an unofficial Avatar Assembly alongside a real legislature (Part 2). Publish its predicted tallies next to the actual roll-call votes, together with:
- fidelity: agreement, override and disown rates, and how review rates change over time (the main evidence between Framings A and B; Part 2B);
- provider concentration and the share of votes following the top 10 delegates, with a review trigger (P4);
- each citizen's delegate match score (P3);
- verification tiers.

Before v0.2, simulate multi-delegate distribution (P5) [R6, R28].

This follows Hidalgo's recommendation for unofficial, non-binding experiments [R12]. It needs no election victory, and it produces the evidence the later stages depend on.

### The Avatar Party approach (Stage 1)

One plausible route to binding influence is to **form a political party whose candidates run on the platform of being bound by Avatar mandates**. This approach:

- Needs no constitutional change *for the transition*, because existing election systems already allow any platform. (The end state, a Proxy Chamber replacing the lower chamber's vote, does need constitutional or legal change; see Stage 2.)
- Avoids the problem that politicians won't vote against themselves. Avatar Party candidates *want* to be bound; that is their platform.
- Allows step-by-step refinement, starting with low-stakes elections (city council, state legislature) and scaling up.

**Historical caution.** The closest real analogues are Demoex (Sweden), Flux (Australia) and the Net Party (Argentina). They show that a mandate-bound seat can be won and held locally (Supported). Demoex held a Vallentuna seat from 2002 to 2014 on a very small campaign budget (about $2,000 in secondary sources, not re-checked) [R20, R29]. A Flux-affiliated councillor held a Greater Geraldton seat; the term is usually cited as 2015–2019, and Flux's party seat count as 2017–19 [R21]. But all three stayed electorally tiny: Flux won 0.15% in the 2016 Senate, and Net Party 1.11% in Buenos Aires in 2013 [R41, R42]. None scaled. In 2013 Demoex merged into Direktdemokraterna, and founder Per Norbäck's 2014 post-mortem says the national push drew scarce time and money away from Vallentuna, and the local seat was lost in 2014 [R40]. Demoex's own history adds that efforts to win other parties' cooperation failed [R39]. Flux was deregistered federally in 2022 for failing increased membership thresholds, and its ACT branch in February 2021 [R21, R32]. The documented proximate causes were institutional (merger, membership thresholds), not a reported platform outage. Both predate LLMs, so they are weak evidence for the AI era; the author adds that the political climate has changed since 2014. Whether a mandate party can scale remains Unsupported, so the local-to-national step should be treated as the main point of failure.

### Compliance enforcement

Avatar Party representatives are held to their Avatar mandate through four layers:

- **Political layer:** Mandate and actual vote are shown side by side, publicly and in real time. A defection becomes news immediately.
- **Selection layer:** Recruit candidates whose temperament suits carrying out delegated decisions rather than acting as independent statesmen.
- **Reputation layer:** An "Avatar compliance score" is the central campaign metric. Falling below a threshold triggers a primary challenge.
- **Brand layer:** For candidates who ran as mandate executors, a "conscience" defense should be treated as a campaign liability and logged as a defection event, not as automatic proof of permanent unfitness.

Compliance is an empirical unknown. No analogue party has published a compliance rate, and an earlier 85–95% estimate has been removed. In Stage 1, the Avatar mandate is a **public whip, not a legal instruction**. That remains true until a jurisdiction creates enforceable mechanisms (agency, recall, or resignation triggers), where its constitution allows that at all. Defections should be logged and published.

*Precedent (v1.2).* Demoex's representative signed a contract to vote by "statistical distribution": with 5 mandates and 60% support, 3 vote yes, and a blank vote is cast when the split cannot be represented. Members rated each agenda item from 1 to 5, and only items averaging above 3.00 went to debate [R20] (Proposals P1, P2). No published compliance rate was found for Demoex or Flux. A pilot should publish logs of mandates against actual votes.

Each of these layers can itself be captured (Limitation 9, and "bootstrap collusion" in Part 6).

### Platform ownership and party integrity *(v1.2)*

- **Own the platform.** The Avatar Party must own its platform code, member data and member list from day one. It must also keep a plan for vendor failure and data portability. Demoex changed voting platforms in 2004 [R39]. Its original provider's reported bankruptcy is Unverified [R30]. The Five Star Movement lost its Rousseau platform in April 2021, when the separate association that ran it ended the relationship [R36].
- **Publish a minimum charter and protect the name.** A party with no policies beyond the mandate can be hijacked. Flux's last state registration, in Western Australia, rebranded as "Liberals for Climate" and was deregistered amid reports of "fake independents" [R33]. The Avatar Party publishes a minimum charter and protects its name and brand.

### Verification in early stages

Before national eID exists, verification can use verified social or ID.me-style accounts, SMS, selfie-with-ID (KYC) checks, in-person registration drives, and progressive trust. These methods are good enough for **Stage 0** and civic signaling, but not for electoral weight, because each can be defeated at the scale of hundreds of thousands of accounts. Under Decision 42, until a published verification tier is met (eID-grade binding is the default bar; whether weaker methods can qualify is an open question), Avatar tallies are civic signals only. They create no voting obligations for candidates and do not feed compliance scores.

### Country-specific paths

- **United States and United Kingdom:** Contest an existing party's primaries or candidate selections, especially amid anti-establishment sentiment on left or right. Insurgent nominations show that outsiders can get on the ballot, not that winners would obey an AI whip. *Author's view (rated Contested):* the US, with its open primaries, is a better starting point than Europe. The author argues that EU leadership is not directly elected and that reform there is unlikely. *Evidence against:* the Commission President is proposed by the European Council and must be approved by a majority of all MEPs; von der Leyen was re-elected 401 to 318 in 2024. That is indirect election, similar to a prime minister [R34]. The bootstrap starts at municipal and national level anyway.
- **Continental Europe:** Form new parties aimed at clearing proportional-representation thresholds (typically 5–10%). Every digital-participation party that has reached national power so far did so under European proportional representation: Five Star (Conte governments), and the Czech Pirates, a junior coalition partner with three ministries from 2021 to 2024 [R35, R36, R45]. Neither bound its MPs to member votes. European municipalities and proportional national parliaments are among the more accessible entry points under PR, if the goal is a party breakthrough rather than binding mandates (Contested relative to the author's US-first view).
- **Smaller advanced democracies (Estonia, Iceland, Switzerland, Taiwan):** Adoption may be easier here, with fewer institutional barriers and digital-government infrastructure already in place. Estonia's eID and i-Voting are the clearest case [R23, R24]. These countries are also natural sites for Stage 0 advisory chambers.
- **Westminster-style parliamentary systems with strong party discipline:** The hardest path, because party leadership controls everything.

### Illustrative timeline (with kill conditions)

The ranges below are illustrations, not forecasts. They depend on eID politics, court rulings, electoral fortunes, and whether Stage 0 evidence turns out favorable.

- **Years 1–3:** Build infrastructure and run Stage 0 advisory chambers. Pilot in non-state governance settings such as corporate boards, professional associations, and DAOs, keeping in mind the DAO evidence on concentration.
- **Years 2–5:** Avatar Party candidates win local elections (Stage 1), with mandates counted only from users at or above the published verification tier.
- **Years 4–8:** State and provincial seats.
- **Years 6–10:** Federal seats in receptive districts.
- **Years 8–15:** Critical mass in some legislatures. The first small country adopts the system formally, in parallel or advisory form.
- **Years 15–30:** A major democracy adopts it formally (Stage 2) through normal democratic processes, if the evidence supports that.

**Kill or pause conditions (illustrative).** Any of the following should halt progress until it is resolved:

- Stage 0 shows that Avatars systematically misrepresent their principals, or misrepresent identifiable groups.
- Delegate or provider concentration exceeds published limits.
- Verification cannot reach the published verification tier that Stage 1 requires.
- Coerced configuration is documented.

This is shorter than a path that starts with constitutional change, but it is still a project of several decades. Major democratic reforms have historically taken about that long.

---

## Part 9: What This Document Does Not Claim

To be clear, this proposal does not claim that:

- AI Avatars produce better policy than human legislators in every case.
- It eliminates political dysfunction, polarization, or capture.
- Implementation is easy or near-term.
- It has no failure modes.
- It is a complete political theory.
- *(v1.1)* Any benefit in Part 3 has been observed. All of them are hypotheses.
- *(v1.1)* An Avatar's vote is equivalent to the citizen casting a ballot in person.
- *(v1.2)* That the author's premise (AI will take over more governing work, and people may drift into relying on it to decide) is an evidence **finding**. It is only a premise, rated Unverified (Part 2B).
- *(v1.2)* Framing A or Framing B is correct. Part 2B sets out the evidence that would decide between them.

The honest claim is narrower: under specific conditions, an AI Avatar system *might* produce better legislative outcomes than current representative democracy on specific dimensions. Other dimensions would stay the same or could get worse. That possibility is worth testing, starting with non-binding experiments. Read every hypothesis in Part 3 through this paragraph; where a Part 3 item seems to claim more, this paragraph governs.

The proposal is a starting point for serious design work, not a finished blueprint.

---

## Part 10: Invitation for Critique

This document began as a two-person dialogue and has since been through a red-team review, an evidence review and a claims audit. It now needs political scientists, ML researchers working on capture and preference fidelity, cryptographers working on verifiable secret voting, legal scholars on binding mandates, digital-democracy practitioners (Estonia, Taiwan, Switzerland), people who have run liquid-democracy experiments or mandate parties, and critics with very different priors.

The evidence review suggests relevant experts and groups, including César Hidalgo, Audrey Tang and g0v, Hélène Landemore, the Collective Intelligence Project, Kahng and Procaccia, Bryan Ford, The GovLab, Lisa Argyle, and the Habermas Machine authors.

Specific invitations:

- Identify failure modes and capture routes not addressed in Part 6, or weaknesses in maintainer governance.
- Stress-test the bootstrap path in your country.
- Propose a measurement protocol and stage-gate thresholds for a Stage 0 advisory chamber.
- Argue for Framing A or Framing B (Part 2B), or propose evidence that would decide between them.
- Judge whether the limitations in Part 4 fundamentally undermine the case for the system.

---

## Appendix A: References

Sources come from the evidence review that informed v1.1 and the claims audit that informed v1.2. Secondary sources are marked.

**Supporting sources for specific claims**

- [S1] GovTrack, "Members literally don't have enough time to read some bills before a vote is held" (2018). https://www.govtrack.us/posts/303/2018-03-29_members-literally-dont-have-enough-time-to-read-some-bills-before-a-vote-is-held-this-change-would-require-they-do
- [S2] The Economist, "America's elephantine spending bills are becoming increasingly unreadable" (2020). https://www.economist.com/graphic-detail/2020/12/29/americas-elephantine-spending-bills-are-becoming-increasingly-unreadable
- [S3] OpenStax, *Principles of Economics 3e*, §18.2 "Special Interest Politics" (Olson-style concentrated-interest logic). https://openstax.org/books/principles-economics-3e/pages/18-2-special-interest-politics
- [S4] Valgarðsson, Jennings, Stoker, Bunting, Devine, McKay et al., "A Crisis of Political Trust? Global Trends in Institutional Trust from 1958 to 2019," *British Journal of Political Science* (2025). https://doi.org/10.1017/S0007123424000498
- [S5] Pew Research Center, "Public Trust in Government: 1958–2025." https://www.pewresearch.org/politics/2025/12/04/public-trust-in-government-1958-2025/
- [S6] U.S. Department of the Treasury, Bureau of the Fiscal Service, *Combined Statement of Receipts, Outlays, and Balances of the United States Government* for Fiscal Year 2025: total outlays $7,010.0 billion ($7.010 trillion). https://fiscaldata.treasury.gov/static-data/published-reports/combined-statements/cs2025/2025_cs-final.pdf
- [S7] Douglas Holtz-Eakin, "The Line Item Veto and Public Sector Budgets: Evidence from the States," NBER Working Paper 2531 (1988); also *Journal of Public Economics* 36 (1988): 269–292. Finds long-run state budgets are not altered by an item veto. https://www.nber.org/papers/w2531
- [S8] David A. Van den Berg, "Veto Politics: Can a Line-Item Veto Reduce Spending?," Federal Reserve Bank of Richmond *Econ Focus / Region Focus* (Spring 2009): 30–31. Summarizes Holtz-Eakin: no statistically significant long-run effect on budget size. https://www.richmondfed.org/-/media/richmondfedorg/publications/research/econ_focus/2009/spring/pdf/feature4.pdf

**Related work**

- [R1] MIT Technology Review, "The simple but ingenious system Taiwan uses to crowdsource its laws" (2018). https://www.technologyreview.com/2018/08/21/240284/the-simple-but-ingenious-system-taiwan-uses-to-crowdsource-its-laws/
- [R2] The GovLab / Crowd.Law, "Case: vTaiwan." https://congress.crowd.law/case-vtaiwan.html
- [R3] The Daily Beast, "Taiwan tried to digitize democracy with vTaiwan. It was a huge flop." https://www.thedailybeast.com/taiwan-tried-to-digitize-democracy-with-vtaiwan-it-was-a-huge-flop/
- [R4] Pascal Sciarini & Anke Tresch, "Campaign Effects in Direct-Democratic Votes in Switzerland," *Journal of Elections, Public Opinion & Parties* 21, no. 3 (2011): 333–357. https://doi.org/10.1080/17457289.2011.588334 ; accepted manuscript: https://archive-ouverte.unige.ch/unige:17305
- [R5] Goldberg et al., *European Journal of Political Research*, selective participation in Swiss votes. https://onlinelibrary.wiley.com/doi/full/10.1111/1475-6765.12493
- [R6] Kling, Kunegis, Hartmann, Strohmaier & Staab, "Voting Behaviour and Power in Online Democracy: A Study of LiquidFeedback in Germany's Pirate Party" (arXiv:1503.07723). https://arxiv.org/abs/1503.07723 Full text: https://ar5iv.arxiv.org/html/1503.07723
- [R7] Kahng, Mackenzie & Procaccia, "Liquid Democracy: An Algorithmic Perspective," *Journal of Artificial Intelligence Research*. https://www.jair.org/index.php/jair/article/view/12261 AAAI 2018 version: https://cdn.aaai.org/ojs/11468/11468-13-14996-1-2-20201228.pdf
- [R8] Caragiannis & Micha, "A Contribution to the Critique of Liquid Democracy," *IJCAI 2019*. https://ijcai.org/proceedings/2019/17
- [R9] Messias, Pahari, Chandrasekaran, Gummadi & Loiseau, "Understanding Blockchain Governance: Analyzing Decentralized Voting to Amend DeFi Smart Contracts" (arXiv:2305.17655). https://arxiv.org/abs/2305.17655
- [R10] Falk, Pathan, Rigas & Tsoukalas, "Blockchain Governance: An Empirical Analysis of User Engagement on DAOs" (arXiv:2407.10945). https://arxiv.org/abs/2407.10945
- [R11] Feichtinger, Fritsch, Heimbach, Vonlanthen & Wattenhofer, "SoK: Attacks on DAOs" (arXiv:2406.15071). https://arxiv.org/abs/2406.15071
- [R12] César A. Hidalgo, "Augmented Democracy" (FAQ; archival page, last updated 2019). https://cesarhidalgo.com/augmented-democracy. Quotations in Part 2A were checked against this page on 4 Nov 2026.
- [R13] Gudiño, Grandi & Hidalgo, "Large language models (LLMs) as agents for augmented democracy," *Philosophical Transactions of the Royal Society A* 382 (2024). https://doi.org/10.1098/rsta.2024.0100
- [R14] Tessler, Bakker, Jarrett, Sheahan, Chadwick, Koster et al., "AI can help humans find common ground in democratic deliberation," *Science* (2024). https://doi.org/10.1126/science.adq2852
- [R15] Anthropic, "Collective Constitutional AI: Aligning a Language Model with Public Input." https://www.anthropic.com/research/collective-constitutional-ai-aligning-a-language-model-with-public-input
- [R16] Huang, Siddarth, Lovitt, Liao, Durmus et al., "Collective Constitutional AI: Aligning a Language Model with Public Input" (arXiv:2406.07814); CIP write-up: https://www.cip.org/blog/ccai. https://arxiv.org/abs/2406.07814
- [R17] Argyle, Busby, Fulda, Gubler, Rytting & Wingate, "Out of One, Many: Using Language Models to Simulate Human Samples," *Political Analysis* (2023). https://doi.org/10.1017/pan.2023.2
- [R18] Bisbee, Clinton, Dorff, Kenkel & Larson, "Synthetic Replacements for Human Survey Data? The Perils of Large Language Models," *Political Analysis* (2024). https://doi.org/10.1017/pan.2024.5
- [R19] Collective Intelligence Project, "The Digital Twin Evaluation Framework." A framework for evaluating digital twins, mainly at group/demographic level; cited here as a starting point to extend, not as an existing benchmark for individual Avatar fidelity. https://blog.cip.org/p/the-digital-twin-evaluation-framework
- [R20] Demoex. Secondary sources only: the official site returned HTTP 500 when the evidence review checked it. https://en.wikipedia.org/wiki/Demoex; see also https://inthesetimes.com/article/online-platforms-giving-accessible-direct-democracy-to-voters
- [R21] Flux (political party). Wikipedia (secondary). https://en.wikipedia.org/wiki/Flux_(political_party)
- [R22] Net Party (Partido de la Red). Wikipedia (secondary); official results at [R42]. https://en.wikipedia.org/wiki/Net_Party
- [R23] e-Estonia, "e-Democracy." https://e-estonia.com/solutions/e-governance/e-democracy/; X-Road: https://e-estonia.com/solutions/interoperability-services/x-road/
- [R24] e-Residency blog, "Firsts from Estonia" (2023 majority-online vote). https://www.e-resident.gov.ee/blog/posts/firsts-from-estonia/
- [R25] Mooers, Campbell, Casella, de Lara & Ravindran, "Liquid Democracy or Direct Democracy? One Theoretical Result and Two Experiments" (arXiv:2212.09715). https://arxiv.org/abs/2212.09715
- [R26] Campbell, Casella, de Lara, Mooers & Ravindran, "Liquid Democracy. Two Experiments on Delegation in Voting," NBER Working Paper 30794 (Dec 2022). https://www.nber.org/papers/w30794
- [R27] "Delegation and Participation in Decentralized Governance" (2025, arXiv:2505.04136). https://arxiv.org/abs/2505.04136
- [R28] Gölz, Kahng, Mackenzie & Procaccia, "The Fluid Mechanics of Liquid Democracy" (arXiv:1808.01906). https://arxiv.org/abs/1808.01906
- [R29] Participedia, Demoex. https://participedia.net/organization/289
- [R30] Direktdemokraterna, history (source of the reported vendor bankruptcy; the link returned 404 when checked on 4 Nov 2026). https://direktdemokraterna.se/en/historia
- [R31] Interactive Democracy blog, "Demoex" (Nov 2014). https://interactivedemocracy.blogspot.com/2014/11/demoex.html
- [R32] ACT Electoral Commission, deregistration of the Flux Party ACT (Feb 2021). https://www.elections.act.gov.au/news/2021/deregistration-of-the-flux-party-act
- [R33] 6 News Australia, "Liberals for Climate" deregistration (Jan 2023). https://6newsau.com/post/liberals-for-climate-party-that-had-no-climate-policies-ran-fake-independents-deregistered
- [R34] "Spitzenkandidat," Wikipedia (secondary). https://en.wikipedia.org/wiki/Spitzenkandidat
- [R35] TorrentFreak, Pirate Party fills three ministerial positions in the Czech government (Dec 2021). https://torrentfreak.com/pirate-party-fills-three-ministerial-positions-in-new-czech-government-211223/
- [R36] ANSA, M5S and Rousseau platform part company (Apr 2021). https://www.ansa.it/english/news/politics/2021/04/23/m5s-and-rousseau-platform-part-company_e569bf2e-d87a-46de-8fdd-fbbbfa9a78d7.html
- [R37] Fortune, the Synthetic Party (Oct 2022). https://fortune.com/2022/10/14/ai-chatbot-leader-lars-the-synthetic-party-discord-russia-ukraine-crimea-policy
- [R38] Global Government Forum, Albania introduces AI-powered minister "Diella" (Sep 2025). https://www.globalgovernmentforum.com/albania-introduces-ai-powered-minister-to-end-corruption-in-public-procurement/
- [R39] Demoex, English history page. http://demoex.se/en/
- [R40] Per Norbäck, "How the Democracy Experiment ended" (16 Sep 2014). https://pernor.wordpress.com/2014/09/16/how-the-democracy-experiment-ended/
- [R41] Australian Electoral Commission, 2016 Senate first preferences by group (VOTEFLUX.ORG: 20,453, 0.15%). https://results.aec.gov.au/20499/Website/SenateStateFirstPrefsByGroup-20499-NAT.htm
- [R42] Government of the City of Buenos Aires, 2013 election results (Lista 901 Partido de la Red: 21,943, 1.11%). https://buenosaires.gob.ar/gcaba_historico/justiciayseguridad/elecciones/resultados-electorales/2013
- [R43] volby.cz, 2017 Chamber election results. https://volby.cz/pls/ps2017nss/ps2?xjazyk=CZ
- [R44] volby.cz, 2021 Chamber election results. https://www.volby.cz/app/ps2021/cs/results
- [R45] OSW, "Czech Republic: Pirates have fallen overboard the government" (2 Oct 2024). https://www.osw.waw.pl/en/publikacje/analyses/2024-10-02/czech-republic-pirates-have-fallen-overboard-government
- [R46] Albanian Telegraphic Agency, Presidency on the decree, Art. 2 (12 Sep 2025). https://ata.gov.al/2025/09/12/presidenca-sot-u-dekretua-kryeministri-do-te-ushtroje-pergjegjesite-per-ngritjen-e-ministrit-virtual-te-inteligjences-artificiale/
- [R47] Amfora, Constitutional Court rejects the Diella challenge (8 Oct 2026). https://amfora.al/kushtetuesja-rrezon-kerkesen-per-diellen-pergjegjesia-mbetet-te-institucionet/

---

## Appendix B: Document History

- v0.1–v0.4: Framework, bill lifecycle, audit layer, COVID and capture stress tests.
- v1.0: Full white paper, including the bootstrap path.
- v1.1: Revised after a 30-issue red-team review and an evidence review. Benefits were recast as hypotheses, and unsourced numbers (85–95% compliance, "tens of billions", the COVID verdict) were removed. Related Work, a staged path, Part 6 expansions and DD38–43 were added.
- **v1.3 (current), 11 November 2026:** Part 2B and the related lines were reworded to the drift framing. People risk drifting into relying on AI to decide; the design keeps decisions with people and uses AI as a tool. The project site now hosts this paper.
- **v1.2:** Revised after the claims audit (41 rows). Changes:
  - Added Part 2B, with the author's premise stated as such and two framings, A (citizen will) and B (AI works, humans oversee), each with its own defense, failure modes, evidence, design differences, and deciding evidence.
  - Corrected the Demoex and Flux record: Demoex's end attributed to the national merger, with sources (demoex.se, Norbäck); the 2004 platform change noted, with the vendor bankruptcy marked Unverified; the Geraldton seat added; Flux and Net Party shares restored from official results.
  - Added delegation evidence to H10 and DD44 (abstain on factual questions), plus Proposals P1–P6.
  - Added platform ownership and a minimum charter to Part 8.
  - Added Europe and proportional representation as entry points, with the author's US-first view (Contested).
  - Added rows for Five Star/Czech Pirates, the Synthetic Party, and Diella (responsibility under the decree and the 2026 court ruling).
  - Added a nonpartisan independence note and references R25–R47, after a final Critic review and fact-check.
