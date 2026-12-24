# Paper mainline, Stage 2: where the paper could go — 2026-12-24

Claude. Paper mainline Stage 2 ([workflow](../reference/PAPER_MAINLINE_WORKFLOW.md)),
for the paper chosen in [Stage 1](PAPER_MAINLINE_SKETCH_20261224.md). Every entry
comes from the official page linked beside it, read on 2026-12-24 through a tool
that returns stored copies of 2026-12-23 and summaries with short quotations.
Read the page itself before acting on a date. Nothing is submitted or registered
by an agent.

**Choice.** First the World Conference on Explainable AI 2027, main track; then
TMLR; then JAIR. **IJCAI 2027 is out for a text drafted by an agent**: its rules
say that authors "must not use AI to generate the initial text".

| | XAI 2027 | TMLR | JAIR | IJCAI 2027 |
|---|---|---|---|---|
| Rank | first | second | third | not possible with an agent's draft |
| Kind | conference, Bari, 7 to 9 July 2027 | journal | journal | conference |
| Dates | upload opens 2027-01-15, closes **2027-02-01**; answer 03-07; final version 03-29 (AoE) | any time | any time; decisions "about 8-12 weeks" | abstract 2027-01-04, paper 2027-01-11 (AoE) |
| Length | full 16 to 20 pages, short 10 to 16, references and appendix included; Springer LNCS form | any, "justified by its content" | "concise"; JAIR form, a conference form is rejected | 7 pages and 2 of references |
| Names | reviewers hidden; authors may hide theirs | hidden both ways | authors known | hidden both ways |
| Code and data | encouraged, no separate supplement | up to 100 MB | appendix, not reviewed; release form for code | up to 50 MB, anonymous |
| Checklist | UNVERIFIED | UNVERIFIED | reproducibility checklist required | UNVERIFIED |
| AI | not an author; user answers for the text | "general-purpose assistive tools" allowed | allowed for language, ideas and analysis; the core must come from the authors | may polish, may not write the first text; statement required |
| Under review elsewhere | not allowed | not allowed; preprint allowed | not allowed | not allowed |
| Money | registration, amount UNVERIFIED | UNVERIFIED | free | fee waived for a first paper |
| Page | [call](https://xaiworldconference.com/2027/call-for-papers/), [dates](https://xaiworldconference.com/2027/important-dates/), [form](https://xaiworldconference.com/2027/submit-article/) | [guide](https://jmlr.org/tmlr/author-guide.html), [policies](https://www.jmlr.org/tmlr/editorial-policies.html) | [guide](https://jair.org/index.php/jair/about/submissions) | [call](https://2027.ijcai.org/ijcai-2027-call-for-papers-main-track/) |

Not judged: IEEE Conference on Games 2027 (Aizuwakamatsu, 2 to 5 August). Its
[page](https://cog2027.u-aizu.ac.jp/) gave no dates or form when read; other
sites name 1 or 2 March, UNVERIFIED.

## Why this order

XAI 2027 asks for this subject, has room for the table of failures inside the
paper, and its date is far enough for Stages 3 to 5. TMLR asks whether the claims
are supported by evidence and accepts work of modest significance, which suits a
paper whose strength is its checks; it has no date to miss. JAIR printed the
nearest earlier work (Krarup et al. 2021) and will ask how this differs. If the
first says no, the text goes to the second; never to two at once.

## Order of the text for XAI 2027, short or full

1. Introduction: "why A and not B", and what an engine's line does not say.
2. Earlier work: the table of Stage 1.
3. Method: the gap, the noise, the ban, the rule; rules fixed before searches.
4. Evidence: four samples; the solved ending; the second engine; silences.
5. Cheaper rules: name the first reply; two lines ([test](../../research/active/rule_state/two_lines.py)).
6. What failed: F1 to F8 of the ledger.
7. Limits: no learner studied, one engine family, a small ending.
8. How to run it again.

## For the user

- Which outlet, whether to hide the author's name, and whether a preprint comes
  first are the user's decisions.
- Each outlet holds the author responsible for every sentence and none accepts an
  AI as author. How much of the text an agent may draft, and how that is
  disclosed, has to be settled before Stage 5. For JAIR the core must be the
  author's own.
- Travel and registration for Bari are not checked.

## Exit gate

One first choice and two alternatives with official page, date read and form: yes.
Dates carry the day they were read: yes. Supplement rules: yes, checklists partly
UNVERIFIED. Order of the text fits the length: yes, in the full form.
