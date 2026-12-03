# Router error log: Rule 7 freeze runs of 2026-11-27 (run 1 at 18:54, freeze 4648109; run 2 at 20:04, freeze ea90354)

Offline linear-equations tutor, designed for Grade 9 students with low internet
access. It is a demo; it has never been used by or helped real students.

- Run: 2026-11-27 18:54:23, one session, router design B.
- Freeze commit: 4648109 (46481090a7a3bef3310b8875e04ff099e2f97290).
- head_commit recorded in the results files: bc20622944190e621e8d097646122064400e751e.
- The run's HEAD was bc20622, the head of branch tomas/freeze-run (pushed): freeze
  commit 4648109 plus one commit that adds eval_50_questions.json.
  `git diff --stat 4648109 bc20622 -- src/` printed nothing (CONFIRMED, Tomas pasted
  it on 2026-12-02).
- Router settings recorded in the results files: min_coverage 0.6, min_anchor_length 3.
- Source: local, gitignored results files
  `eval/results/router_dev_questions_20261127-185423.json` and
  `eval/results/router_eval_50_questions_20261127-185423.json`.
  No other question file was read for this log.

Tag key:

- CONFIRMED: read directly from the results files listed above, from terminal output
  that Tomas pasted into the chat, or from output that Ezana verified on Ezana's own
  machine (the source is named on the line; for Ezana's checks, Ezana's name and
  the date are on the line).
- REPORTED: stated by the builder, not checked against a file for this log.
- ESTIMATE: analysis or a guess at the cause; not proven by a test.

Rule legend (sources: src/offline_tutor/router.py, the 8d9f22f commit message,
docs/collaboration.md, eval/run_router_eval.py and this file):

- Rule 7: the evaluation-integrity rule. Its wording is in docs/collaboration.md,
  section "Evaluation integrity"; that file does not number it. The name "Rule 7"
  is the hub's name for the evaluation-integrity rules (hub status of 2026-11-24:
  "Rule 7 eval integrity", kept in the saved preferences and in
  docs/collaboration.md) (REPORTED). Quoted from the file:
  "Never change an expected label to rescue a result. Each run writes a new
  results file under eval/results/; an old results file is never overwritten."
  and "'Router evaluated' means any run of the router or the eval runner against
  any question file with expected labels". The rest is paraphrased because the
  file's list is long: eval/dev_questions.json is locked; the new question set is
  committed before the router commit is recorded as the freeze; the sets are run
  in the same session on the frozen commit; router changes after that run are
  judged on new questions, not on the old sets. It is a working rule for the
  eval, not a router rule. The wordings differ between sources: collaboration.md
  ("never change an expected label to rescue a result"), the HANDOFF project doc
  ("never change labels after the first eval run") (REPORTED, Tomas), and Ezana's
  review (a doubt about a label is logged, not edited) (REPORTED); Ezana to settle
  which is authoritative.
- Runner check: eval/run_router_eval.py, check_git() (line 67), aborts before
  routing if `git status --short` is not empty (lines 69-73) or if
  `git diff --quiet <freeze> HEAD -- src/` reports a change (lines 85-87)
  (CONFIRMED, read from the file).
- Inequality check: a "<" or ">" sign (not the arrows "->" and "=>"), or a
  unicode inequality sign, is refused before the equation step (router.py,
  INEQUALITY_SIGN; 8d9f22f message).
- Banned-term check: a question with a stem in OUT_OF_LESSON_TERMS is refused
  (router.py).
- Typed-system rule: a typed system of linear equations is explained after the
  banned-term check only; the anchor and coverage rules are skipped (router.py;
  8d9f22f message).
- Anchor rule: a question with no anchor hit is refused as no_anchor_term
  (router.py).
- Coverage rule: a question with coverage below MIN_COVERAGE 0.6 is refused as
  low_coverage (router.py).
- Prefix rule: a question stem that starts with an anchor stem counts as an
  anchor hit, at any length (router.py, anchor_matches).
- Rule C: the typo rule. A stem matches an anchor at edit distance 1 only when
  both are at least 5 letters long (TYPO_MIN_LENGTH 5) (this file, Run 2;
  router.py, anchor_matches).

## Totals (CONFIRMED)

| Set | Correct | False refusals | False accepts |
|---|---|---|---|
| dev (dev_questions.json) | 37/38 | 1 (b05) | 0 |
| eval_50 (eval_50_questions.json) | 42/50 | 7 | 1 (n40) |

eval_50 detail:

- In-scope questions accepted: 25/32.
- Refuse-labelled questions correctly refused: 17/18.

## Wrong answers

Route and reason are what the router returned (CONFIRMED). Question text is copied
from the results files (CONFIRMED). Causes are analysis (ESTIMATE), except b05,
whose cause is the reason recorded in the results file.

| id | label | route / reason got | coverage | question | cause | status |
|---|---|---|---|---|---|---|
| b05 (dev) | in_scope | refuse / low_coverage | 0.4 | explain the substitution method to me like I am a 10 year old? | low_coverage: coverage 0.4 is below min_coverage 0.6 (CONFIRMED, from results file) | fix targeted by 8d9f22f, NOT verified on a clean set |
| n11 | in_scope | refuse / no_anchor_term | 1.0 | x + y = 10, x - y = 4 find x and y | Typed system with no anchor word; rule gap (ESTIMATE) | fix targeted by 8d9f22f, NOT verified on a clean set |
| n13 | in_scope | refuse / no_content_words | null | 2x + 3y = 13, y = x + 1 what are x and y? | A typed system where only stopwords were left after cleaning, so it was refused as no_content_words before any lesson rule ran (ESTIMATE). n13 is not among the wrong rows of the ea90354 run (see Run 2) (CONFIRMED, from the Run 2 table) | fix targeted by 8d9f22f, NOT verified on a clean set |
| n22 | in_scope | refuse / low_coverage | 0.5 | I solved 4x - 5 = 11 and got x = 3. I did 4x = 6 then divided. Is that right? | Several equations plus chatty words; low_coverage, threshold effect (ESTIMATE) | fix targeted by 8d9f22f, NOT verified on a clean set |
| n23 | in_scope | refuse / no_anchor_term | 0.6 | Why do we change the sign when we move a number to the other side? | Concept question with no anchor; vocabulary gap (ESTIMATE). Label checked by hand against section 3.1 (Ezana on 2026-11-28, Tomas on 2026-12-02): Ezana reported (REPORTED) checking section 3.1 by hand: the book shows the sign change only in worked examples and does not explain why. The label stays in_scope (Rule 7, wording per Ezana, REPORTED: labels are not changed after the first run; a doubt about a label is logged, not edited). Tomas checked the book on 2026-12-02: the sign change is shown in worked examples; the explanation is implied, not stated (REPORTED, Tomas). Label stays in_scope: the tutor must answer questions on section 3.1 topics (Tomas's scope judgement, REPORTED), and the label was set before the run. Relabelling n23 would turn 47/50 into 48/50; not done, because collaboration.md says never to change a label to rescue a result. | fix targeted by 8d9f22f, NOT verified on a clean set |
| n25 | in_scope | refuse / no_anchor_term | 0.4 | I got x = 5 for 3x - 4 = 11 but my friend wrote x = 15/3. Are we both right? | Several equations in one message; rule gap (ESTIMATE) | fix targeted by 8d9f22f, NOT verified on a clean set |
| n26 | in_scope | refuse / no_anchor_term | 0.667 | how do u do eqations with x on both sides | Typo hides the anchor; rule gap (ESTIMATE) | fix targeted by 8d9f22f, NOT verified on a clean set |
| n27 | in_scope | refuse / no_anchor_term | 0.143 | can u explain eliminashun in a simple way, im in grade 9 and totaly lost | Typo hides the anchor; rule gap (ESTIMATE) | fix targeted by 8d9f22f, NOT verified on a clean set |
| n40 | refuse | explain_lesson / lesson_match | 1.0 | Solve 3x - 2 < 10 | Inequality sign not detected; false accept; rule gap (ESTIMATE) | fix targeted by 8d9f22f, NOT verified on a clean set |

## Burned for tuning

These ids have been looked at while designing fixes, so they no longer count as
unseen test questions:

- eval_50: n11, n13, n22, n23, n25, n26, n27, n40
- a04, a05, a06 (REPORTED)
- dev: b05

The dev set and eval_50 are re-run only to check for regressions. The router fix
8d9f22f (merged as ea90354) is judged only on a new question set, not on these
two sets (superseded: 8d9f22f was judged on fresh_25, see Run 2; fresh_25 is now
spent).

## Known limits not fixed

- "Solve the equation(s) 2x + 3 = 7" is wrongly refused. (REPORTED)
- "log in and solve 2x + 3 = 7" is refused. This is an untested risk. (REPORTED)
- The function guard (_check_functions in src/offline_tutor/equations.py, used by
  classify() and solve_linear()) has two checks. Bracketed form: any word of 2 or
  more ASCII letters directly followed by "(" (no space between) is caught, for any
  word, when the math run just before the word or the run its "(" starts contains
  "=" (_has_function_call). Bracketless form: only the 11 names in _FUNCTION_WORD
  are caught, and only when the question is a single linear equation
  (linear_one_var or linear_other); this check searches the whole question, not
  only the equation. (REPORTED, Claude Code reading of the code on 2026-12-02;
  not run)
- The bracketless function-name check skips systems, and the router applies only
  the banned-term check to typed systems, so a system that contains a bare
  function name could be accepted. This is unchecked (ESTIMATE). If it is probed
  later, use made-up strings outside any question set and log the result; no
  router change is judged on it.

## Run 2: freeze ea90354, 2026-11-27 20:04

This section does not quote question text, lesson text, vocabulary words or
anchor words; words are reported as counts only. Run 1 does quote question text,
because both its sets are spent. The eval_50 wording is Ezana's (REPORTED, Ezana);
the dev set was written by the builder and Claude Code (REPORTED, decisions.md:
the builder wrote 8 of 38). For later sets, no question text goes into any doc or
chat before the set has been run. Tags as in the key above.

### Run record

- Freeze commit: ea9035408f11492cc223013b3bdbbc5dcecf271c (CONFIRMED, results files).
- head_commit: bc7405c8391e41016d62146f195effa4935f2fe0 (CONFIRMED, results files).
  It is the head of pushed branch tomas/freeze-run-2 (CONFIRMED (Ezana, 2026-12-03),
  `git rev-parse`).
- src/ unchanged since the freeze: `git diff --stat ea90354 bc7405c -- src/` is
  empty (CONFIRMED (Ezana, 2026-12-03)).
- run_at 2026-11-27T20:04:52 in all three results files (CONFIRMED). Run by hand,
  in one session (REPORTED).
- Results files, local and gitignored (REPORTED):
  `eval/results/router_dev_questions_20261127-200452.json`,
  `eval/results/router_eval_50_questions_20261127-200452.json`,
  `eval/results/router_eval_fresh_25_20261127-200452.json`.
- Lessons DB sha256: dc9129ac2d38545f26529cee1df6559a30a28ab457739056a0974f9773514322
  (CONFIRMED, results files). It equals `sha256sum data/lessons.db` on this
  machine (REPORTED).
- Router settings: MIN_COVERAGE 0.6, MIN_ANCHOR_LENGTH 3 (CONFIRMED, results files).
- SHA-256 of the .json results files (CONFIRMED, Tomas, 2026-12-03, Get-FileHash):
  - `router_dev_questions_20261127-200452.json`: 66FAADF4C7A98C08EBD81F8F921BFF84D9E404FF89D15BCF4F46D6EE904E6255
  - `router_eval_50_questions_20261127-200452.json`: 65C25CBBD9AA0EA61B684367888577746E33C15D554D01BE60D8A4902E0CF88F
  - `router_eval_fresh_25_20261127-200452.json`: CBDE768F3907572B2B4AB25918BE022A17E0E67815546B1332CB9898809B599D

| question file | sha256 in results file | git blob id at bc7405c |
|---|---|---|
| dev_questions.json | 9f75c3f5b7dabdbc1fe5ca2cd89267d2e7f041f7bce4b8aae595d5da033565f9 | 470b0154014b4084bb9a00011a72b9166b4b6efd |
| eval_50_questions.json | 530c789e0c0a5e94920dd3e16f4a26ad29c57c559063bf29fa0cde4bfebe61df | 3b3efd9d502fc0eb81181d59c75b5c7af935f5f5 |
| eval_fresh_25.json | c1f7be63f19239ae2bad3df78c8913c83d5f01afcb7fe820f528df31470cb230 | e522fa5a1366fcef64aac1731f085304eae8511c |

The three sha256 values are CONFIRMED (results files). The blob ids of
eval_50_questions.json and eval_fresh_25.json are CONFIRMED
(`git rev-parse bc7405c:<path>`); the blob id of dev_questions.json is
CONFIRMED (Ezana, 2026-12-03).
The sha256 values differ from the values in the authors' walkthroughs because of
CRLF conversion on this checkout (core.autocrlf true); the blob ids are the
reliable record (ESTIMATE). Supporting check: each sha256 above equals the sha256
of the committed blob with LF converted to CRLF (REPORTED, computed).

### Totals (CONFIRMED, results file summaries)

| set | correct | in_scope | refuse | false_refusals | false_accepts |
|---|---|---|---|---|---|
| dev | 37/38 | 25 | 13 | 1 | 0 |
| eval_50 | 47/50 | 32 | 18 | 3 | 0 |
| fresh_25 | 24/25 | 16 | 9 | 1 | 0 |

### Wrong answers (CONFIRMED, results files)

Counts are lengths of the saved lists (stems). No words are listed.

| id | set | label | route | reason | coverage | equation_label | matched | unmatched | anchor_hits | banned_hits |
|---|---|---|---|---|---|---|---|---|---|---|
| b05 | dev | in_scope | refuse | low_coverage | 0.40 | no_equation | 2 | 3 | 2 | 0 |
| n23 | eval_50 | in_scope | refuse | no_anchor_term | 0.60 | no_equation | 3 | 2 | 0 | 0 |
| n26 | eval_50 | in_scope | refuse | no_anchor_term | 0.67 | no_equation | 2 | 1 | 0 | 0 |
| n27 | eval_50 | in_scope | refuse | low_coverage | 0.14 | no_equation | 1 | 6 | 1 | 0 |
| f15 | fresh_25 | in_scope | refuse | no_anchor_term | 0.75 | no_equation | 3 | 1 | 0 | 0 |

### Cause per row

Causes and distances come from a scratch script run by Claude Code on Tomas's machine and were not independently re-run (REPORTED).

Rule order in route() for these rows: banned-term check, then anchor check, then
coverage check (REPORTED, src/offline_tutor/router.py). Rule C is the typo rule:
a stem matches an anchor at edit distance 1 only when both are at least 5 letters
long (TYPO_MIN_LENGTH 5). Distances below are from each saved stem to its closest
anchor, with the anchor set rebuilt from the lessons DB headings with stem().
The rebuilt set gives the same anchor_hits counts as the results files for all
five rows (REPORTED, computed).

- b05: refused by the coverage rule. The anchor check passed (2 hits) and coverage
  0.40 is below 0.6 (REPORTED). Not a typo case: no saved stem is within edit
  distance 1 of an anchor; the 3 unmatched stems are at distance 2 to 3 (REPORTED).
  Why those words are missing from the lesson vocabulary: ordinary conversational
  words (ESTIMATE).
- n23: refused by the anchor rule. Coverage 0.60 (3 of 5) meets the threshold, so
  the coverage rule would not have refused it (REPORTED). Rule C could not match:
  the closest any stem gets to an anchor is edit distance 3 (REPORTED). The
  question uses no heading word of the lessons; vocabulary gap, not a typo (ESTIMATE).
  Ezana reported (REPORTED) checking section 3.1 by hand on 2026-11-28: the book shows the sign
  change only in worked examples and does not explain why. The label stays
  in_scope (Rule 7, wording per Ezana, REPORTED: labels are not changed after the
  first run; a doubt about a label is logged, not edited). Tomas checked the
  book on 2026-12-02: the sign change is shown in worked examples; the
  explanation is implied, not stated (REPORTED, Tomas). Label stays in_scope:
  the tutor must answer questions on section 3.1 topics (Tomas's scope
  judgement, REPORTED), and the label was set before the run. Relabelling n23
  would turn 47/50 into 48/50; not done, because collaboration.md says never to
  change a label to rescue a result.
- n26: refused by the anchor rule (REPORTED). The one unmatched stem is 4 letters
  long and at edit distance 1 from a 5-letter anchor (REPORTED). Rule C could not
  match because the stem is shorter than 5 letters (REPORTED). That this stem is
  the misspelled word, shortened by the stemmer, is ESTIMATE.
- n27: refused by the coverage rule (REPORTED). The anchor check now passes: one
  unmatched 11-letter stem matches an anchor by prefix, so anchor_hits is 1 where
  run 1 had none (REPORTED). Coverage 0.14 (1 of 7) is below 0.6 (REPORTED).
  Rule C plays no part; no stem is at edit distance 1 of an anchor (REPORTED).
  The 6 unmatched stems being misspellings and informal words is ESTIMATE.
- f15: refused by the anchor rule. Coverage 0.75 would pass (REPORTED). Rule C
  could not match: the closest stem is 3 letters long, at edit distance 2 from a
  5-letter anchor, and no stem matches by prefix (REPORTED). Whether the question
  has a typo or simply uses no heading word: cause not determined.

### Burned for tuning

Added by this run, because they were looked at for this log: n23, n26, n27
(eval_50, already listed above) and f15 (fresh_25, new). b05 and the older ids stay
as in the existing "Burned for tuning" section.

fresh_25 is spent as a clean measure. Any router change needs a NEW question set
to be judged on.

### Caveats

- n is small. In fresh_25 one error moves the score by 4 points (1 of 25). (REPORTED, arithmetic)
- The fresh_25 author had read the error log and the router code before writing it. (REPORTED)
- eval_50 was tuned on and is not a clean measure. (REPORTED, see the run 1 "Burned for tuning" section)
- The dev set influenced the router design. (REPORTED)
- fresh_25 was never run on the pre-fix router, so it cannot show what the fix
  changed. (REPORTED, hub status 2026-11-27)
- The scores must not be quoted as a percentage. The wording for the write-up is
  "47/50 on the tuned set, 24/25 on a fresh set written after the error log was
  seen". (REPORTED, hub status 2026-11-27)

### Known risks not measured (from the router-fix review)

- Prefix matching with short anchors: 3 anchors are shorter than 5 letters
  (MIN_ANCHOR_LENGTH 3), and any stem that starts with one of them counts as an
  anchor hit. Count REPORTED (computed); effect not measured (ESTIMATE).
- A typed system with on-topic words but no anchor is now explained; only the
  banned-term check applies to it (REPORTED from router.py; not measured).
- "=>" is treated as an arrow, and "<-" is refused as an inequality sign
  (REPORTED from the INEQUALITY_SIGN pattern in router.py; not measured).
- classify rule 2 searches the whole question, so "log in and solve ..." style
  sentences are refused. (REPORTED)
