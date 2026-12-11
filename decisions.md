# offline-tutor: decisions and summary
 
Last updated: 2026-12-09 (sections 14 and 15 supersede earlier sections where they conflict). Items marked **(recommended)** were suggested by Claude and not yet explicitly confirmed by you. Items marked **(estimate)** are Claude's rough numbers, not measurements.
 
## 1. Goal
An offline AI tutoring app with an agent feature, built to increase educational accessibility for students in low-internet areas. A small language model runs on the device itself, so no internet is needed. The app is for the builder's college application portfolio: it needs to work and be demonstrable, not be production-ready.
 
## 2. About the builder and setup
- Solo developer, some coding experience, no mobile app experience.
- Can work up to 4 hours a day. Plan on about 15-20 productive hours a week, and budget about 100-140 hours total for this project before the application deadline (estimate).
- Windows laptop. Already installed: VS Code (with Claude extension), PostgreSQL, Docker, Android developer tools.
- Test phone: 6 GB Samsung M13.
- Uses Claude Code on the $20 plan for coding (usage limits apply). Uses this Claude Project ("offline-tutor") for consulting and explaining concepts.
- Uses a voice-to-text transcriber, so some words in messages may come out wrong.
- Wants honest evaluations of their understanding, including when it is bad.
## 3. Decisions made by the builder
- **Audience and subject:** Grade 9 students, math. First unit for development and testing: linear equations.
- **Purpose:** portfolio item for college applications (regular decision, this cycle, deadline about early January 2027). Only needs a working demo.
- **Offline means fully offline,** including the AI model running on the device.
- **Platforms:** Android phones and desktop (Windows).
- **Target device floor:** 4 GB RAM (not yet verified; only a 6 GB phone is available for testing).
- **Agent features wanted:** explain and chat, generate and grade quizzes, track weaknesses and adapt.
- **Chat stays tied to the lessons** (does not answer outside the lessons).
- **One student per device.**
- **Reply time:** 5-10 seconds was the original target (see risks about this).
- **Content source:** Ethiopian Grade 9 math textbooks, as text-based PDFs (not scanned).
- **Language:** English first. Amharic is out of scope for this cycle.
- **Distribution:** not needed for the demo. APK sharing by SD card or Bluetooth is a later idea.
## 4. Recommended approach (recommended, pending your confirmation)
- **No fine-tuning.** Use the textbooks as a lesson library with retrieval: split into sections, store in SQLite, find matching sections, and have the model explain only those.
- **Code grades math, never the model.** SymPy checks answers (including equivalent forms such as x=4, 4=x, 8/2). Each question stores a verified worked solution, and the model only explains it.
- **Quizzes from templates.** Parameterized templates (for example `ax + b = c` with controlled number ranges) with SymPy-verified solutions. The model never generates quiz answers.
- **Deterministic refusal.** If retrieval finds nothing above a score threshold, the app says "I can't help with that" without calling the model.
- **Grader cases stored as JSON** (input, expected result) from day one, so a Kotlin port can reuse them.
- **SQLite, not PostgreSQL,** because the app runs on a phone with no server. Docker and PostgreSQL are not needed for this project.
- **Search:** start with SQLite full-text search (FTS5). Add embeddings later only if search quality is poor.
- **No device-to-device sync.** One student per device makes it unnecessary.
- **No cloud AI inside the app for now.** Optionally use a cloud model only while building (to draft solutions, hints, and translations), always human-reviewed, then bundle the reviewed content.
- **Delivery in tiers:**
  - Tier A: Windows demo with retrieval, refusal, grader, quizzes, 50-question eval, demo video, and a one-page write-up. This is the commitment.
  - Tier B: Android version without the model (stored lessons, quizzes, grading, weak topics). Stretch. A Termux-based prototype (running the Python tutor on the phone) is a possible shortcut, still to be tested.
  - Tier C: model running on the phone. Only if phone measurements allow. Unlikely within the deadline.
- **Model shipped as a separate file** loaded from storage, not inside the APK, if the model is on the phone.
- **Mastery tracking:** simple per-skill counters first; spaced repetition later.
- **Wording of claims:** say the app is "designed for" low-internet students. Do not say it "helped students" unless students actually used it.
## 5. Tech stack
| Tool | Purpose |
|---|---|
| Python 3.12, uv | Prototype language and environment |
| Git + GitHub (repo kept private for now) | Version control |
| VS Code + Claude Code | Coding with Claude |
| Ollama | Quickly comparing small models |
| llama-cpp-python | Running the model from code (same engine family as the phone) |
| GGUF models: Qwen2.5 1.5B, Llama 3.2 1B, Gemma 3 1B; later Bonsai 1-bit and Gemma 4 | Tutor "brain", to be compared (the Bonsai and Gemma 4 claims come from a third-party article and are unverified) |
| SQLite (FTS5) | Lessons, questions, progress, search |
| PyMuPDF | Extracting textbook text (Tesseract OCR only if scanned) |
| SymPy | Checking math answers |
| pytest, Ruff, Pyright | Tests and code quality |
| Android Studio (NDK, CMake), Kotlin, or Termux | Android route (Tier B), to be decided after week 1 |
| Claude Code plugins (quick-gate-python, Code Review; later Android Emulator QA) | Optional helpers |
 
## 6. Timeline (estimate, regular decision, about 10 weeks)
Week 1 runs Oct 26 - Nov 1. If you start late, keep the Nov 29 checkpoint and Dec 20 freeze and cut scope instead of moving them.
 
| Week | Dates | Target (done when) |
|---|---|---|
| 1 | Oct 26 - Nov 1 | Done: repo, tooling, laptop timing of qwen2.5:1.5b, PDF recon. **Not done** (moved to week 2): phone measurements, Termux experiment, 10-equation spot-check. |
| 2 | Nov 2-8 | **First:** `docs/phone-test.md` has first-token time (~500-token prompt), tokens/sec, peak RAM, and a 15-minute sustained run on the M13, plus the exact phone chip. Termux experiment done. 10 Grade 9 equations spot-checked against the PDF. **Gate:** if no model gets a usable speed, the model becomes optional. Then: 3-model comparison on 10 questions with a scored table. Retrieval finds the right chunk for 20 in-scope questions and refuses all 10 off-topic questions without calling the model. |
| 3 | Nov 9-15 | SymPy grader passes 20+ JSON cases. Start the verified question bank (about 20 questions). Ask a teacher or 3-5 students for a session now. |
| 4 | Nov 16-22 | Terminal tutor wired together; Phase 1 criteria (CLAUDE.md) pass. |
| 5 | Nov 23-29 | 50-question eval run (30 in-scope, 10 off-topic, 10 adversarial); every error logged. **Checkpoint Nov 29.** |
| 6 | Nov 30 - Dec 6 | Tier A demo video and write-up draft. Buffer week. |
| 7-8 | Dec 7-20 | Tier B Android route (Termux polish, or Kotlin app with lessons, quiz, and grader checked against the JSON tests). **Feature freeze Dec 20.** |
| 9 | Dec 21-27 | Student or teacher session if arranged, final video, README, write-up. Holiday buffer. |
| 10 | Dec 28 - Jan 3 | No new features. Bug fixes only; submit with margin before the earliest deadline. |
 
**Nov 29 checkpoint rule:**
- If Tier A is done and the eval is clean, go for Tier B (or the Termux route).
- If Tier A is not done, drop Android entirely. Polish the desktop demo and report the phone measurements honestly.
**Cut order if you slip:** (1) Android, keeping the phone measurements; (2) student session, using one teacher's feedback instead; (3) quiz variety, weak-topic ranking, UI polish; (4) the model (a stored-explanations tutor is still a working tutor). Do not cut the eval, the grader tests, deterministic refusal, or the phone measurements.
 
Earlier estimates (prototype in 2-3 weeks, 4-5.5 and 7-9 months for a student-ready Android version) are superseded by the plan above.
 
## 7. Biggest hurdle and risks
- **Biggest hurdle:** getting a ~1B model to be accurate and fast enough on a phone. Only real device testing answers this.
- **Reply speed:** on a weak CPU the model may generate only a few tokens per second (guess, not measured). A full explanation could take much longer than 10 seconds. Design for short replies or streaming, and keep quizzes and grading model-free.
- **4 GB is untested.** The M13 has 6 GB. Do not claim 4 GB support until a real 4 GB phone is tested.
- Small models make arithmetic and reasoning errors, hence code-based grading.
- Math input and equation display on a phone are real UI work.
- Text-based PDFs may still have broken or split equations (cleanup needed).
- Textbook and model licensing must be checked before distributing anything.
- First-time Android development is the phase most likely to overrun.
- Applications, essays, school, and test prep compete for the same hours.
- Claude Code usage limits on the $20 plan: save it for Python weeks.
- Student or teacher access takes time to arrange, and consent and privacy for under-18s need a teacher or guardian involved.
- Claude Code cannot see the phone, judge answer quality, or watch students: those parts stay with the builder.
## 8. Reference: Ivy
An Ethiopian solo developer's tutoring project (AWS AIdeas finalist) with a cloud tutor, voice calls, proactive calling, and an offline Android layer. The builder's project matches only its offline layer. Ivy is not to be copied (code, name, branding), but it suggests the idea is feasible. Its claims, including its 10-student pilot, are self-reported.
 
## 9. Open questions
1. Which Grade 9 unit counts as "linear equations"? Does it span more than one unit?
2. Do the target schools accept a link or demo video, or only an essay mention?
3. Can you get a teacher or 3-5 students for a session by week 3?
4. Does Termux run the Python tutor on the M13?
5. What are the textbook licensing terms (for publishing anything beyond a short excerpt)?
6. Which small model performs best on linear equations on the real phone?
7. ~~Does the laptop have at least 8 GB RAM?~~ Answered: 8 GB total; Intel i7-8665U, 4 cores / 8 threads. About 3.7-3.8 GB free only with everything closed; 389-679 MB free with the usual apps open.
8. Can you borrow a real 4 GB phone for a day (needed only before claiming 4 GB support)?
9. Amharic and an optional online mode: out of scope for this cycle.
## 9a. Measurements so far (laptop only, no phone numbers yet)
- **qwen2.5:1.5b via Ollama, laptop, CPU only, warm run, one easy question:** 8.77 s total, 14.5 tokens/s, 126 tokens; 1.2 GB loaded at 4096 context. Single run, not a benchmark.
- **llama3.2:1b and gemma3:1b:** pulled, not yet timed.
- qwen gave LaTeX once when not told otherwise, so always send "plain text only" in the prompt.
- **llama-cpp-python 0.3.36:** imports, but has not generated text yet (`scripts/llama_smoke_test.py` written, not yet run).
 
## 9b. PDF findings (details in `docs/pdf_recon.md`)
- `G9-Mathematics-STB-2023-web.pdf`: 375 pages, text-based (only 4 near-empty pages), no OCR needed.
- Unit 3 "Solving Equations" is PDF pages 116-161. 3.1 (one-variable linear equations) is about 117-119; 3.2 (systems in two variables) about 120-133. Printed page + 11 = PDF page.
- Extraction defects: brackets extracted as Ethiopic letters (U+123A/U+123B); math-italic variable letters; Unicode minus; equations split across lines; repeated unit header and page-number footer; bullets on their own lines.
 
## 9c. Environment versions
Python 3.12.10, uv 0.13.1, git 2.55.0, ruff 0.17.1, pyright 1.1.414, pytest 9.1.1, llama-cpp-python 0.3.36, sympy 1.14.0.
 
## 10. Chats in this Project
- Concepts (explain new ideas), Setup and troubleshooting, Planning, Brainstorm and grill.
- Added: Content and curriculum, Model testing log, Weekly review.
- Later: Android and mobile (Tier B), Student testing and feedback.
- Tip: chats do not share context, so keep this file, README.md, and CLAUDE.md as the shared record. End important chats with a three-line summary to add here.

## 11. Status as of 2026-10-31
### Setup: done
- Environment (confirmed by command output): Python 3.12.10, uv 0.13.1, git 2.55.0, ruff 0.17.1, pyright 1.1.414, pytest 9.1.1, sympy 1.14.0, llama-cpp-python 0.3.36 (prebuilt CPU wheel, no compiler needed), PyMuPDF (MuPDF 1.28.5; use `import pymupdf`, not `fitz`).
- Laptop: i7-8665U (4 cores, 8 threads), 8 GB RAM (7,998 MB). About 3.7-3.8 GB free only with everything closed; 389-679 MB free with the usual apps open. Close Chrome, Edge, VS Code and Claude Code before any timing test. (Answers open question 7.)
- Docker and PostgreSQL are installed but not needed and were not running.
- Network is slow and unreliable. Downloads time out; rerun the same command (`ollama pull` resumes). Set `$env:UV_HTTP_TIMEOUT = "300"` for uv.
- Repo: on GitHub as a private repo (privacy NOT yet verified in the browser). First commit pushed. A second commit (`.gitignore`/.gitkeep fix) is local only. Several other changes are uncommitted (see below). `uv.lock` must not be committed yet.
- Claude Code works well when given one scoped task with explicit "do not" rules and a required walkthrough at the end.

### Measurements so far (laptop, CPU only, one easy question, so a rough figure only)
- qwen2.5:1.5b via Ollama, warm run: 8.77 s total, 14.5 tokens/s, 126 tokens, prompt eval 0.08 s (52-token prompt). Loaded size 1.2 GB at 4096 context.
- llama3.2:1b and gemma3:1b are pulled but NOT yet timed.
- qwen answered with LaTeX once and in plain text when told "Plain text only, no LaTeX." The app must always send that instruction, and the grader must still cope with LaTeX.
- llama-cpp-python imports, but it has NOT yet generated text. `scripts/llama_smoke_test.py` exists but has not been run. Ollama's downloaded model file may load directly in llama-cpp-python (unverified).
- The M13 phone is expected to be much slower than this laptop (my recollection is a weak CPU; not measured). A 500-token-prompt first-token measurement is still needed.
- llama-cpp-python 0.3.36 generated text on 2026-10-31 (laptop, CPU, 4,119 MB free, n_ctx 2048, 4 threads) from Ollama's qwen2.5:1.5b blob file loaded directly: load 2.11 s (probably disk-cached), first token 0.60 s (prompt only ~40-50 tokens, estimated), 13.06 tokens/s (108 tokens, approximate count), answer correct, plain text. Single run. A ~500-token-prompt first-token measurement is still needed, on laptop and phone.
- Cleanup committed locally (3 commits after b033920); nothing pushed yet; uv.lock intentionally uncommitted.

### Textbook PDF (reported by Claude Code; not yet independently checked)
- Text-based (no OCR needed). 375 pages, about 411k characters. 4 near-empty pages: 3, 11, 374, 375. No built-in table of contents.
- Printed page number + 11 = PDF page number.
- Unit 3, "Solving Equations", is PDF pages 116-161. 21 of 25 "linear equation" matches are in Unit 3.
  - Section 3.1 (about pages 117-119): one-variable linear equations, a short revision.
  - Section 3.2 (about pages 120-133): systems of two equations in two unknowns. Most of the material.
  - Section page ranges were calculated from the contents page, not read page by page.
- Known extraction defects: brackets come out as Ethiopic letters (about 290 in Unit 3); variables are Unicode math-italic letters; minus is U+2212; displayed equations are split across lines; every page has a repeated unit header and page number; odd spacing; contents-page leaders become U+FFFD. A normalizer is needed (NFKC, a minus mapping, a bracket mapping, line joining, header and footer stripping).
- Extracted text lives in `data/extracted/` (git-ignored). `docs/pdf_recon.md` holds titles and page numbers only.

### Code in the repo (reported by Claude Code)
- `scripts/compare_models.py`: Ollama model comparison, SymPy grading, CSV output to git-ignored `results/`. `tests/test_compare_models.py`: 47 tests, passing. `tests/data/questions.json`: 12 self-written questions (10 in scope, 2 to be refused).
- ruff, ruff format, pyright, pytest all clean as reported. I have not run them myself.
- Known bug: the minus/times/divide replacements in `clean_answer` are corrupted ("mojibake"), so they never match, and the tests don't catch it.
- To delete: `scripts/bench_models.py` and `scripts/questions.json` (superseded). To move: `book_test.py` into `scripts/`.
- `pyproject.toml` still says "high school students". `pymupdf` is not listed anywhere, so plain `uv sync` would remove it and llama-cpp-python. Plan: put pymupdf in an "extract" dependency group; keep llama-cpp-python as a documented manual install.
- Rule: write non-ASCII characters in code as `\u` escapes. Set `$env:PYTHONUTF8 = "1"` to avoid console encoding errors.

### Not done / unverified
- GitHub shows Private with no PDFs, `.gguf` or `.venv`.
- Real llama-cpp-python generation test.
- Timing of llama3.2:1b and gemma3:1b; the 10-question comparison.
- Human spot-check of about 10 equations against the PDF (my eyes on the page, not Claude Code's).
- Whether the model-comparison script has ever been run against real models.
- M13 phone measurements, the Termux experiment, and any 4 GB phone test.
- Textbook licensing terms.
- The commit email question (commits carry a personal email; decide before ever making the repo public).

### Decisions still needed
1. Scope of "linear equations": section 3.1 only, or 3.1 plus 3.2. Current suggestion (not yet confirmed): ingest both sections as lessons, but build the grader and quiz templates for 3.1 only in Phase 1.
2. Reply-time target: first token under 10 s, and a full short answer (about 100 tokens) under about 15 s on the phone (proposed, not confirmed).
3. Keep the current commit email or switch to GitHub's private noreply address.

### Timeline update
Week 1 (Oct 26 - Nov 1) targets NOT met: phone measurements, Termux experiment, 10-equation spot-check. Moved to the start of week 2. The Nov 29 checkpoint and Dec 20 feature freeze are unchanged. Cut order is unchanged.

### Next steps
1. Run the Claude Code cleanup and commit task (fix mojibake, delete the old bench files, fix pyproject, update docs, three commits, no push).
2. Verify the commits yourself (`git log --oneline -5`, `git status --short`).
3. Spot-check about 10 equations on 2 PDF pages against the extracted text.
4. Run the llama-cpp-python smoke test with everything closed.
5. Run the 3-model comparison with everything closed; time llama3.2:1b and gemma3:1b.
6. Confirm GitHub shows Private, then push.
7. Write the text normalizer with tests (using made-up strings, never textbook text), then lesson chunks in SQLite (FTS5).
8. M13 phone measurement and Termux experiment (exact steps to be written in the chat).
 
- 2026-11-12 environment recorded (requirements-lock.txt, docs/environment.md with sizes and SHA-256 of the PDF and model). Canonical = the original repo: PyMuPDF/pymupdf4llm/pymupdf-layout 2.0, onnxruntime 1.31.0, numpy 2.5.4, pytest 9.1.1, ruff 0.17.1, pyright 1.1.414, sympy 1.14.0, llama-cpp-python 0.3.36 (prebuilt wheel, installed separately). A fresh unpinned install on the friend's PC got PyMuPDF 2.1, onnxruntime 1.31.1, pytest 9.2.0, ruff 0.17.4: real drift. Both environments pass 394 tests and give the same 32 chunks (3.1: 6, 3.2: 26). Friend's duplicate environment commit is to be discarded (reset to origin/main), then his venv rebuilt from the lock file. Model SHA-256 183715C4...2818A5B4 matches Ollama's blob name.
- PyMuPDF is AGPL (to verify); dev-time only (extract group), never shipped in the app.

- 2026-11-12: both machines verified identical: the pip freeze files hash identically and compare clean (friend's venv rebuilt from requirements-lock.txt). Remaining closure checks: same top commit, same PDF/model hashes, friend's model run.
- Task split (proposed): Tomas owns router/refusal, terminal tutor, eval runner, existing pipeline code, phone work, teacher session. Friend owns model testing (Q4 llama, fixed seed, token counts, 500-token benchmark), adversarial questions (new file), quiz templates for 3.1. Reviews cross-way. Branches, no direct pushes to main, eval files never edited after a run.

- 2026-11-12 SETUP COMPLETE on both machines: same commit, same lock-file environment (freeze hashes identical), same PDF and model hashes. Friend's llama-cpp-python run (single run, specs not yet recorded): load 2.46 s, first token 1.08 s, 11.16 tokens/s, 108 tokens, correct; builder's run for comparison: 2.11 s, 0.60 s, 13.06 tokens/s. Differences within single-run noise until repeated with specs.

## 14. Updates 2026-11-19, 2026-12-07 and 2026-12-08
Tags (Rule 10): CONFIRMED = pasted terminal output, or output Ezana verified on his machine (the source is named); REPORTED = a person or Claude Code said so, no output seen; ESTIMATE = analysis or plan. Sections 14.1-14.6 are the 2026-11-19 record as drafted then; where 14.7-14.12 disagree with them, the later entries win.

### 14.1 Confirmed (a builder ran it and saw the output)
- Full test suite 442 passed; ruff check, ruff format --check and pyright clean (Tomas, branch tomas/router-refusal).
- llama-cpp-python 0.3.36 still imports in the venv (Tomas). uv.lock (dated 2026-10-24) is an untracked leftover from early setup; it stays uncommitted and is hidden locally with .git/info/exclude.
- The locked dev set eval/dev_questions.json has sha256 9F75C3F5B7DABDBC1FE5CA2CD89267D2E7F041F7BCE4B8AAE595D5DA033565F9 (Tomas).
- Router constants, read from the code by Tomas: OUT_OF_LESSON_TERMS has 10 stems (applic, congruenc, dimens, inequ, non, polygon, probabl, statist, trigonometri, vector); the lesson anchors are 15 (addit, definit, elimin, equat, graphic, linear, method, remark, revis, solv, substitut, system, tabl, two, variabl). The out-of-lesson list was derived from docs/pdf_recon.md at commit 1d2dc76.
- Router tests: 30 in tests/test_router.py (Tomas ran them).
- Tests/grader_cases.json has 88 cases, and 134 tests with 'grader' in their name pass (Tomas, 2026-11-19)

### 14.2 Reported (Claude Code said so; not independently checked)
- The equation engine's classify() labels: linear_one_var, system, linear_other, nonlinear, no_equation, invalid.
- The lesson vocabulary has 210 stems.
- The eval runner (eval/run_router_eval.py): refuses to run unless the tree is clean and nothing under src/ has changed since the freeze commit; writes each result to a new file in eval/results/ and never overwrites; accepts several question files in one call. It has not been run on any labelled file. Only run() is tested, not the command-line main().
- docs/collaboration.md is on main (commit 38f811e). Ezana's GitHub username was corrected in e6fc5e8 after Ezana reviewed it (Tomas reported the merge succeeded).

### 14.3 Refusal and routing: design B (built and committed before any eval)
This replaces the "score threshold" wording in CLAUDE.md and README.md, which still need a joint edit.
- The model is never used, and no BM25 score is used.
- Step A, typed equations (through the engine): linear_one_var goes to solve_equation; nonlinear is refused (nonlinear_equation); system, linear_other, no_equation and invalid continue to step B.
- Step B, words: lowercase letters only; drop single letters and the 102 stopwords; stem with SQLite's porter tokenizer (the same as the lesson index). No content words: refuse. Any out-of-lesson term: refuse. No anchor term: refuse. Word coverage in the lesson vocabulary below MIN_COVERAGE: refuse. Otherwise explain_lesson.
- Constants fixed before any eval: MIN_COVERAGE 0.6 (a first guess, not measured), MIN_ANCHOR_LENGTH 3, generic heading words (example, activity, exercise, unit, section, introduction, review).
- Decision by Tomas on 2026-11-17, before any eval: removed four ordinary English words (further, regular, similar, summari) from the banned list, and dropped anchors shorter than 3 letters.
- Known risks, not measured yet: an in-scope question with none of the 15 anchors is refused (for example one that only uses the word "coefficient"); a typed system of equations is explained from the lesson but not solved by code; "non" is banned because it comes from the Non-linear Equations section, which is not ingested.

### 14.4 Evaluation integrity (Rule 7, wording as clarified by Tomas on 2026-11-17) (superseded: docs/collaboration.md is authoritative, see 14.12)
- "Router evaluated" means any run of the router or the eval runner against any question file with expected labels, including eval/dev_questions.json. Building the router and running its unit tests on made-up data is not an evaluation.
- Order: (1) Ezana commits eval/adversarial_questions.json without reading router code or results. (2) Tomas commits the router and records that commit ID as the freeze. (3) Tomas runs the dev set and the adversarial set in the same session on the frozen commit; each result goes to a new file under eval/results/. (4) Tomas does not open the adversarial file before step 3. (5) Router changes after step 3 are judged on new questions, not on the old sets.
- Freeze commit: 1654704 (router constants). To be confirmed by both. (Superseded: see the freeze IDs in 14.7.)
- The adversarial file must use the same fields and labels as the dev file: id, question and label are required; section, source, note and previous_label are optional; labels are in_scope or refuse. Any other field makes the runner abort.

### 14.5 Collaboration
- docs/collaboration.md is the source of truth for ownership, branches, fixed interfaces and the contributions log. It supersedes the "Task split (proposed)" line of 2026-11-12 at the end of section 11.

### 14.6 Open and pending (as of 2026-11-19; see 14.12 for the current list)
- Ezana: adversarial set; benchmark harness (branch ezana/model-benchmark, in progress); explanation prompt builder; quiz templates; progress tracking.
- Tomas: first run on the dev and adversarial sets after Ezana's commit; terminal tutor (the interfaces in docs/collaboration.md must be agreed first); phone work and docs/phone-test.md.
- Unverified: the grader's final test totals; the llama.cpp rebuild on the phone (result never reported); textbook licensing; 4 GB support.
- Targets: the Nov 19 target (dev run recorded) is at risk because the adversarial set is not committed yet. Nov 29 and Dec 20 do not move.
- Known issues unchanged: single-letter English words are read as variables; the grader's "rounded" code fires for 4.001 vs 4; non-ASCII characters remain in normalize.py and test_normalize.py; CLAUDE.md and README.md still say "score threshold".

### 14.7 Overdue update (recorded 2026-12-07)
Phone (CONFIRMED: measured by Tomas, pasted output; recorded in docs/phone-test.md on main, merged in f084aff; Ezana reviewed the written record, not the phone):
- Samsung SM-M135FU, Exynos 850, 32-bit Android, Termux; llama.cpp 7d7f028 with a local patch.
- 16-run sustained mean 2.15 tokens/s; prompt processing 4.81 to 5.05 tokens/s at 512 tokens; peak memory 1.02 GiB.
- Meaning (ESTIMATE): interactive replies with this model on this phone are not practical.
- The week-2 gate in section 6 (if no model gets a usable speed, the model becomes optional) is NOT triggered, because only one model was tested.

Tier B and scope:
- Tier B (the tutor on Android without the model) is a GO, decided at the Nov 29 checkpoint. REPORTED (hub status 2026-12-03; the written record was owed).
- Tier B route: the same Python tutor in Termux as a text interface; Termux chosen over a Kotlin app. Approved by Tomas, 2026-12-07.
- Scope decision (2026-11-24 status): scope stays linear equations, sections 3.1 and 3.2.

Interfaces and plans:
- Chunks type, agreed by both on 2026-11-24: a list of dictionaries with id (a number), kind ("explanation" or "example") and text. Renamed PromptChunk in f369a21.
- GUI plan: a minimal Gradio GUI; Tomas owns it, Ezana reviews. Gradio is a joint dependency (Ezana agreed in the hub, 2026-12-07; REPORTED).

Router freeze IDs (CONFIRMED in docs/error_log.md on branch tomas/error-log, not yet on main):
- First freeze run: router 1654704 (2026-11-20).
- Run 1 freeze: 4648109 (2026-11-27 18:54).
- Run 2 freeze: ea90354 (2026-11-27 20:04, the final run).
- Results wording for later write-ups: 47/50 on the tuned set; 24/25 on a fresh set written after the error log was seen. Never as a percentage.

Added 2026-12-08 (recommended by Ezana):
- Router fix 8d9f22f (merged as ea90354): typed-system rule, inequality-sign refusal, anchor prefix rule, TYPO_MIN_LENGTH 5. REPORTED (Ezana, 2026-12-08). Section 14.3 still describes design B as of 2026-11-19; where they differ, this entry is newer.
- solve_linear guard: 9b9214d on branch tomas/guard-solve-linear, subject "Guard solve_linear: bracketless function names, check after analysis"; files src/offline_tutor/equations.py and tests/test_solve_linear_guard.py, 49 insertions and 8 deletions (CONFIRMED, Tomas's pasted git show --stat, 2026-12-08). It is part of origin/main (CONFIRMED, git merge-base --is-ancestor printed 0, 2026-12-08). Gates when pushed on 2026-11-25: 493 passed, 41 files formatted, pyright clean (CONFIRMED by Tomas at that time, per the hub status of 2026-11-25). Ezana's review status is not recorded here.
- n23: the label stays in_scope; relabelling would give 48/50; not done, because docs/collaboration.md forbids changing a label to rescue a result. REPORTED (Ezana, 2026-12-08).

### 14.8 Standing delegation (2026-12-07)
- Technical decisions inside Tomas's own files are made by Tomas's side chat and Claude Code, and are recorded here ending with: "Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule." Ezana agreed to this wording (hub, 2026-12-07). REPORTED.
- Technical decisions inside the files Ezana owns under docs/collaboration.md are made by Ezana's side chat and Claude Code and are recorded here ending with: 'Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.' A choice Ezana makes himself is recorded as 'Decided by Ezana'. REPORTED (Ezana, side chat, 2026-12-07).

### 14.9 The 8 defaults and Ezana's 4 defaults of 2026-12-07
1. Product: the Gradio app on the laptop plus the Tier B text interface in Termux. Approved by Tomas, 2026-12-07. (superseded 2026-12-09, see section 15)
2. The model is an optional --explain in the terminal tutor and a GUI toggle: OFF by default, laptop only, run by hand, solve route only, no Rule 6 change, and no check until Ezana's explain_check.py exists. Approved by Tomas, 2026-12-07. (superseded 2026-12-09, see section 15)
3. The lesson route is trimmed to the top chunks; the router stays FROZEN and is never run against a labelled file. Approved by Tomas, 2026-12-07. (superseded 2026-12-09, see section 15)
4. Gradio is installed by hand with uv pip install; pyproject.toml and requirements-lock.txt change only through a joint reviewed commit. Approved by Tomas, 2026-12-07.
5. No textbook or model files in the repo or any release; the demo shows refusal, solving and at most a few lines of lesson text. Approved by Tomas, 2026-12-07.
6. Write-up and demo script drafts use tags and "designed for", never "helped students". Approved by Tomas, 2026-12-07.
7. Phone files go over as a locally built zip copied by USB. Approved by Tomas, 2026-12-07. (parked 2026-12-09, see section 15)
8. Ezana's quiz.py, progress.py and explain_check.py are not on main; Tomas does not touch them. Approved by Tomas, 2026-12-07.

Ezana's 4 defaults of 2026-12-07, Decided by Ezana (REPORTED, Ezana, side chat, 2026-12-07):
- Quiz scope is section 3.1 only.
- Per-skill counters.
- explain_check.py last.
- The interface is agreed first.
- Ezana states that Tomas agreed ("AGREED") to the quiz interface on 2026-12-07. REPORTED by Ezana; Tomas reported sending his AGREED line on 2026-12-08 (REPORTED, hub).

### 14.10 Lesson-route trim (branch tomas/tutor-trim: bccfd04, 7085ab4, 62b3b53, a958be9)
- D1: show at most 2 chunks; the second only if it has the same section as the top-ranked one. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D2: each chunk body is cut to 600 characters: whitespace collapsed first, then cut at the last sentence end if it is past half the cap, otherwise at the last space, then an ellipsis. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D5: ellipsis form: after a sentence end it reads `<sentence> ...`, and after a space cut `<words>...`. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D6: no matching by subsection (revisit only if a wrong-subsection chunk is seen). Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D7: the heading is shown once (a first line equal to the heading is removed). Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D16: the heading is also removed when it is a prefix of the whitespace-collapsed text. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D17: a period after `Step <number>` (or after a number that is the very first token) is not a sentence end. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D3: tests use invented strings only. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D4: not used.

Known limits:
- D8: example chunks (heading like `<context> > Example N`) still show their own label twice. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- "Example 2." and bare list numbers can still count as sentence ends.
- Punctuation right after a stripped heading is not stripped.
- D16 would partly strip a longer first-line title that merely starts with the heading.
- The two chunks are in best-first order, not lesson order.
- D20: Ezana withdrew his note that a rank-versus-id test was needed, because rank order is already tested in tests/test_tutor_trim.py with ids 7, 3, 5 (REPORTED, Ezana; message date not recorded). Remaining OPTIONAL follow-ups, all small: revert the rename of the test in tests/test_tutor.py (its name now overclaims) or add a comment; add a docstring sentence on the title-prefix limit (D16). Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D22 (resolved 2026-12-09, see 14.12 and section 15; history kept): in Tomas's hand check of 2026-12-08 (REPORTED) a lesson reply stopped after Step 1 of a numbered procedure because of the 600-character cap (D2), and the two chunks shown came from different headings of section 3.2 although D1 shows the second chunk only when its section matches.

Review and merge status (2026-12-08):
- Ezana approved all four commits: bccfd04, 7085ab4 and 62b3b53 (read as the combined diff) and a958be9. REPORTED (his messages of 2026-12-07 and 2026-12-08). He did not run the gates.
- Tomas's own gates: 570 passed, ruff check clean, ruff format 46 files, pyright 0 errors. CONFIRMED (pasted terminal output).
- tomas/tutor-trim was merged to main as c7e51c9 on 2026-12-08; the gates were run on the merged main with the same output. CONFIRMED.

### 14.11 GUI (branch tomas/gui: 21a01e8, 3e3fcd6, c18f6df, 4869601)
21a01e8 is the GUI commit after the rebase onto tomas/tutor-trim.
- D9: the branch is stacked on tomas/tutor-trim. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D10: the logic is in src/offline_tutor/gui_core.py with no gradio import; a thin scripts/tutor_gui.py is the only file that imports gradio. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D11: no model and no explain toggle yet (Task D). Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D12: the screen is a title, one question box, a Submit button, an output with a label (Solved, Refused, From the lesson, Could not read), three example buttons with made-up strings, and a footer saying it is designed for offline use. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D13: offline and privacy: analytics off, bound to 127.0.0.1, no share link, no upload components, and a system-fonts-only theme so no font is fetched. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D14 and D18: pyright stays clean with and without gradio installed, through a file-level comment in scripts/tutor_gui.py only. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule. Not yet verified without gradio installed (ESTIMATE); Ezana runs the gates on the merged main without gradio.
- D15: the equation is shown once (the solved reply already starts with it). Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- D19: Gradio 6.33.0: the theme is passed to launch(), because Blocks(theme=) is deprecated. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- Gradio 6.33.0 and 45 packages were installed by hand. c18f6df appended 46 lines (45 packages plus one comment) to requirements-lock.txt; no existing line changed; no llama-cpp-python pin.
- The pyproject.toml gui group (gradio==6.33.0) is in 4869601; the message of c18f6df wrongly says it contains it.
- tomas/gui head 4869601 approved by Ezana, no required changes (REPORTED, Ezana, 2026-12-08).
- Ezana checked on his machine (CONFIRMED by Ezana): 4 commits, 5 files, 317 insertions, 0 deletions; pyproject.toml adds only the gui group gradio==6.33.0; requirements-lock.txt gets 46 added lines (45 pins plus a dated comment), no deletions, no llama-cpp-python line, no package name twice; gradio is imported only in scripts/tutor_gui.py; tests/test_gui_core.py uses only invented strings. He did not run the GUI or the gates.
- tomas/gui was merged to main as 7f22c78 on 2026-12-08 after Ezana's review (REPORTED).
- c7e51c9 was made on 2026-12-08 at 09:56 +0300 (CONFIRMED, Tomas's pasted output of git show -s --format=%ci c7e51c9).
- origin/main was 7f22c78 (CONFIRMED, Tomas's pasted output of git ls-remote origin main, 2026-12-08); since then main moved to 743c88d (trim-cap merge) and 5fb3e69 (contributions-log row); origin/main was 5fb3e69 on 2026-12-09 (CONFIRMED, Tomas's pasted output of git ls-remote origin refs/heads/main, 2026-12-09; time of day not recorded). For the current state of main see section 16.
- Gates on the merged main: 584 passed, ruff check clean, 49 files formatted, pyright 0 errors (REPORTED by Tomas, pasted in his side chat).
- Hand check, REPORTED by Tomas on 2026-12-07 (no output pasted): the screen solved a one-variable equation, refused an off-topic question, showed a trimmed lesson for a lesson question, and the example buttons worked.
- Hand check with Wi-Fi off (REPORTED, Tomas, 2026-12-08): the page loaded; an equation showed Solved; an off-topic question showed Refused; the footer was unchanged; no network lines in the terminal.

Ezana's three optional notes (2026-12-08):
- The footer says the screen needs no internet connection; observed once with Wi-Fi off (REPORTED).
- D21: test_every_reply_kind_has_a_label uses a hard-coded set instead of typing.get_args of ReplyKind; it is fixed together with Task D. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- scripts/build_lessons_db.py is the real script name: CONFIRMED (Tomas's pasted terminal output: it is in the file list of origin/main and is the path in the "not found" message of scripts/tutor_gui.py).

### 14.12 Open items
- As of 2026-12-09 afternoon: tomas/error-log: approved by Ezana at f8c0fa3; the tidy is done as f5ff1f1 (removes 3 code-line references, cuts one repeated n23 sentence; only docs/error_log.md changed; diff CONFIRMED in the hub, pasted -U0 output, 2026-12-09); pushed; Ezana's yes on f5ff1f1 pending; not merged.
- Rule 7 wording (decided): docs/collaboration.md is authoritative; Ezana accepted Tomas's statement on 2026-12-03 (REPORTED, Ezana, 2026-12-08); the stricter older wording is a practice, not the rule.
- Merging ezana/eval-50 and ezana/eval-fresh (answered): per the hub status of 2026-12-07, Ezana merges his original commits after Tomas reviews them, gates first (REPORTED, hub status 2026-12-07).
- Superseded 2026-12-09: see section 15 (priorities).
- As of 2026-12-09 afternoon (merges after that are in the contributions log): Reviews pending: this decisions section (tomas/decisions-section-14), tomas/error-log f5ff1f1, tomas/delegation-v2 396faa9. Ezana approved 5965080 of this decisions section on condition that his required changes are made (REPORTED, Ezana, 2026-12-08); they are in the follow-up commit, which he checks (stat and diff only).
- Optional follow-ups from D20 (14.10): revert the test rename in tests/test_tutor.py or add a comment; add a docstring sentence on the title-prefix limit (D16).
- D21 (14.11): replace the hard-coded set in test_every_reply_kind_has_a_label, together with Task D.
- D22 (14.10): RESOLVED. tomas/trim-cap head 426bae5 was merged to main as 743c88d on 2026-12-09; gates on the merged result 579 passed, ruff clean, 49 files formatted, pyright 0 errors (REPORTED, Claude Code walkthrough). The decisions are in section 15. History, as recorded on 2026-12-08: cause not yet known: the section field may be coarser than the heading, or the rule has a bug. A fix task is planned on branch tomas/trim-cap: first measure chunk lengths and the section values (numbers only, no text), then decide the cap, a step-list rule and a continuation line. Nothing is decided yet.

Ezana's open items (his words; REPORTED, Ezana, 2026-12-08):
- ezana/quiz: quiz.py and tests; commits 6b67ed3 and 08f30f6; pushed (origin/ezana/quiz exists, REPORTED, Claude Code review report 2026-12-09); gates 581 passed on f084aff is REPORTED, not CONFIRMED; merged with main 5fb3e69 in a throwaway branch: 628 passed, ruff clean, 51 files formatted, pyright 0 errors (REPORTED, Claude Code, 2026-12-09). Tomas's yes was typed in the hub on 2026-12-09 at 14:33 and 14:42, based on Claude Code review reports (REPORTED); ezana/quiz is on main as of e0e6516 (CONFIRMED).
- progress.py.
  - data/progress.db is gitignored, by .gitignore line 20, the pattern *.db (CONFIRMED, Tomas's pasted output of git check-ignore -v data/progress.db, 2026-12-08).
  - The interface (agreed 2026-12-07, REPORTED, hub status of 2026-12-08): progress.py with SkillProgress, record_attempt, get_progress, weak_topic, reset_progress.
  - Tomas reported sending his AGREED line on 2026-12-08 (REPORTED, hub); its text is not recorded here.
  - ezana/progress 157a2d6 is pushed (REPORTED, Ezana's walkthrough, 2026-12-09); gates 602 passed, ruff clean, 51 files formatted, pyright 0 errors (REPORTED); Tomas's yes was typed in the hub on 2026-12-09 at 14:33 and 14:42, based on Claude Code review reports (REPORTED); ezana/progress is on main as of e0e6516 (CONFIRMED).
- explain_check.py (only if time remains).
- The real benchmark ran on 2026-12-09 (section 15); doc commit 6031821 on ezana/model-benchmark (REPORTED, Ezana's walkthrough, pushed); Tomas's yes was typed in the hub on 2026-12-09 at 14:33 and 14:42, based on Claude Code review reports (REPORTED); ezana/model-benchmark is on main as of e0e6516 (CONFIRMED).

## 15. 2026-12-09 decisions and facts
Tags as in section 14 (Rule 10).

Decisions (tomas/trim-cap, merged as 743c88d; see D22 in 14.12):
- Shown lesson text is whole chunks, never cut; MAX_LESSON_CHUNKS stays 2. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- Explainer prompt budget: n_ctx 2048 (scripts/llama_smoke_test.py), 256 tokens reserved for the answer, prompt budget 1,792 tokens, estimated at 2 characters per token plus 8 tokens per chat message; the explainer copy is cut only between paragraphs. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- If the top heading plus first paragraph exceeds the budget, the explainer is skipped and the student still sees the full text. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- Shown text still collapses whitespace; restoring paragraph breaks is folded into the explanation work (Ezana agreed in the hub 2026-12-09). Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.
- tutor.py still uses its own stand-in _build_prompt, not build_explain_prompt; wiring them is part of the explanation work. Decided under Tomas's standing delegation of 2026-12-07 (made with Claude Code); Tomas may overrule.

Benchmark run by Ezana on 2026-12-09, raw output pasted in the hub (CONFIRMED):
- Qwen2.5-1.5B Q4_K_M, 4 threads (CONFIRMED).
- 495 prompt tokens: first word 7.6 s median, 12.6 tokens/s, peak 1799 MiB (CONFIRMED).
- 979 prompt tokens: first word 15.2 s, 12.4 tokens/s, peak 1807 MiB (CONFIRMED).
- The 1,800-token target was not reachable (4 chunks gave 979 tokens), so the worst case is not measured (CONFIRMED).
- Outputs were identical across runs (CONFIRMED).
- Run 1 stopped at the 150-token test limit (CONFIRMED).

Model licence:
- Qwen2.5-1.5B-Instruct is Apache-2.0 (model card, checked 2026-12-09, CONFIRMED).
- The download source of our .gguf file is NOT recorded (open item).
- Qwen2.5-3B-Instruct uses the qwen-research licence (CONFIRMED, model card front matter, checked 2026-12-09); not used, terms not read.

Laptop (REPORTED, Claude Code report in Tomas's session, 2026-12-09): Intel Core i7-8665U, 4 cores / 8 threads, 7.8 GB RAM, no dedicated GPU.

Priorities and scope, 2026-12-09 (REPORTED, Tomas, hub). Ezana agreed to the new desktop app replacing the Gradio screen, with phone/Tier B parked, in his message typed in the hub on 2026-12-09 at 14:40 (REPORTED):
- Tier B (phone) is parked; a laptop PC is the minimum target. Stated by Tomas (REPORTED).
- The demo is a new desktop app replacing the Gradio screen: local sign-in profile (name and optional PIN, local only, no cloud), a home page "Welcome to Offline Tutor" with cards for Grades 9 to 12, a subject list, and a chat with modes Auto (default), Study plan, Explain, Solve. Only Grade 9 Maths is live; everything else shows "Coming soon". Stated by Tomas (REPORTED).
- Maths explanations: longer model-written explanations grounded in the verified solution, streamed; graphs and illustrations drawn by the app; no textbook snippets or page images; linear equations only for now (non-linear needs a router change and a new question set under Rule 7); the router stays frozen. Stated by Tomas (REPORTED).
- Defaults accepted by Tomas 2026-12-09 (REPORTED): linear only with graphs; no book snippets; benchmark first (done); Ezana owns explain_prompt.py and explain_check.py; Tomas owns the tutor and the app. Approved by Tomas, 2026-12-09 (REPORTED).
- Delegation v2: Ezana typed his yes in the hub on 2026-12-08 19:45; Tomas confirmed in person at 19:53 (CONFIRMED in the hub). Rule 11 is on branch tomas/delegation-v2 (396faa9), merge status is in the contributions log.

## 16. 2026-12-10 state of main
Tags as in section 14 (Rule 10).

- main is e0e6516; gates 664 passed, ruff clean, pyright 0 errors (CONFIRMED by Tomas's pasted output, 2026-12-10).
- Eval sets: the 50-question set (eval/eval_50_questions.json) has 32 in_scope and 18 refuse, against a planned 30/20; the fresh set (eval/eval_fresh_25.json) has 16 in_scope and 9 refuse (REPORTED by Ezana). Labels were not edited (Rule 7).
- Review basis: the five Ezana merge commit subjects (7b28c7a, d3c8cb2, a131097, 1c315ee, 2af768e) read "(reviewed by Tomas)". Tomas's yes was typed in the hub on 2026-12-09 at 14:33 and 14:42, based on Claude Code review reports (REPORTED). History is not rewritten; the contributions-log rows carry the accurate wording.
- docs/model_benchmark.md: Ezana has not yet read it; no number from it goes into the write-up until he has.

Ezana's decisions for progress.py, the quiz and the benchmark doc (reconstructed from hub review notes, confirmed by Ezana 2026-12-10 (REPORTED)):

progress.py (157a2d6):
- SkillProgress is a frozen dataclass: skill, attempts, correct, accuracy. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- Public functions: record_attempt(db_path, skill, correct), get_progress(db_path, skills=()), weak_topic(db_path, min_attempts=3), reset_progress(db_path). Tomas's yes to 157a2d6 was typed in the hub 2026-12-09 at 14:42, based on the Claude Code report (REPORTED). The 157a2d6 commit message says 'agreed with Tomas on 2026-12-07'; the hub's records do not confirm that date. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- Storage is one sqlite3 table skill_progress: skill as primary key, attempts, correct, with CHECK attempts >= 0 and 0 <= correct <= attempts. Counters only, no question or answer text. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- record_attempt is an upsert. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- record_attempt raises TypeError if correct is not a bool, and ValueError for an empty skill. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- get_progress returns skills in the caller's order with repeats dropped; with no skills given, it uses plain string sort order. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- weak_topic compares exact fractions, not floats. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- reset_progress empties the table and keeps it. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- The parent folder of db_path is not created; the caller must make sure data/ exists. Documented in the docstring; no test covers it. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- Every call creates the table if it is missing, so a read at a wrong path creates an empty database there. Documented in the docstring; no test covers it. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- skill is a plain str; progress.py does not import from quiz.py, and the app must use the quiz skill names. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- Eleventh decision (a process rule; there is no code to check it against): ruff format on a branch's own new files is allowed, followed by a full gate re-run and a mention in the walkthrough. Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.

quiz.py (08f30f6):
- The error class is QuizVerificationError, renamed from VerificationError to avoid a clash with equations.VerificationError. Tomas accepted the name (REPORTED, hub). The quiz skill names are "3.1.one_side" and "3.1.both_sides". Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.

benchmark doc (6031821):
- Memory in the 2026-12-09 results is reported in MiB (bytes / 1024^2), per docs/model_benchmark.md line 87 and the two results tables. The blank template table (line 68) and the script's printed header (scripts/bench_explain.py line 466) still say 'peak MB' although the script divides by 2**20. OPEN ITEM: relabel them. The two peak-memory lines in decisions.md section 15 that said MB were corrected to MiB in 2cd05b9 (CONFIRMED). Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
- Derived prompt-speed figures are labelled ESTIMATE; the doc states what was not measured (explanation quality was not measured). Decided under Ezana's standing delegation of 2026-12-07 (made with Claude Code); Ezana may overrule.
