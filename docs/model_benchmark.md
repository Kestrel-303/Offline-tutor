# Model benchmark: explain prompt

Status: harness built and tested with a fake model. First real results
(Qwen2.5-1.5B Q4_K_M, laptop only) are in "Results 2026-12-09" below. The
template tables under "Machine" and "Results" are still blank for future runs.

## Purpose

Measure how fast each candidate model (about 1-1.5B parameters, Q4 GGUF)
answers a realistic tutor prompt: a system instruction, section 3.1 lesson
chunks, a stored worked solution, and a student question. This is a speed
and memory benchmark, not an accuracy benchmark.

## Method

Script: `scripts/bench_explain.py`. Results are written to
`results/bench_explain_<YYYYMMDD-HHMMSS>.json` (gitignored, never overwritten).

Example:

```
python scripts/bench_explain.py --threads 4 --model qwen-q4=models/<file>.gguf
```

Settings (proposed by Ezana and Claude chat, not yet validated):

| setting | proposed value |
|---|---|
| counted runs per model | 5 (plus 1 warm-up, not counted) |
| seed | 1234 (same for every run) |
| temperature | 0.0 |
| max tokens | 150 |
| n_ctx | 2048 |
| threads | required, set by hand (no default) |
| target prompt tokens | 500 |
| tolerance | 50 |

- Prompt: built with `build_explain_prompt(question, solution, chunks)`. Until
  `src/offline_tutor/explain_prompt.py` exists, the script uses a temporary
  stand-in with the same signature. The JSON records which one was used.
- Chunks: section 3.1, kinds explanation and example, in id order, added until
  the prompt (counted with each model's own tokenizer through its chat
  template) is within tolerance of the target. If the target can't be
  reached, the JSON says so. Filler text is never added.
- Each run re-evaluates the full prompt (the prompt cache is reset), so time
  to first token includes prompt processing.
- Recorded per model: load time, prompt tokens, completion tokens, time to
  first token, total time, tokens/second (completion tokens / (total - TTFT)),
  peak process working set, available RAM before load, GGUF file type, and
  whether all counted runs gave identical output (by sha256).
- The results don't store any lesson text or answer text. They hold only
  chunk ids, token counts, answer lengths and hashes.

## Machine (fill in by hand)

| field | value |
|---|---|
| CPU model | |
| RAM | |
| available RAM at start | |
| date | |
| Chrome, Edge, VS Code, Claude Code closed (yes/no) | |
| llama-cpp-python version | |
| threads used | |

## Results

| model | file_type | prompt tokens (target hit) | load s | TTFT s median (min-max) | total s median (min-max) | tok/s median (min-max) | completion tokens | peak MB | identical outputs |
|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | |

## Results 2026-12-09

Tags: CONFIRMED = raw output Ezana pasted in the hub, cross-checked against
the result JSON files. ESTIMATE = computed from the confirmed numbers.
REPORTED = Claude Code report in Tomas's session, not checked by hand.

Run on Ezana's laptop with other apps closed. Model `qwen-q4` =
`models/qwen2.5-1.5b-q4_k_m.gguf`, GGUF file_type 15 (Q4_K_M), 4 threads,
llama-cpp-python 0.3.36, prompt builder `offline_tutor.explain_prompt`,
5 counted runs plus 1 warm-up, seed 1234, temperature 0.0, max tokens 150,
n_ctx 2048.

Hardware (REPORTED): Intel Core i7-8665U, 4 cores / 8 threads, 7.8 GB RAM,
no dedicated GPU.

Peak memory is the process peak working set in MiB (bytes / 1024^2).

### Run 1: target 500 prompt tokens (CONFIRMED)

Result file: `results/bench_explain_20261209-112217.json` (not committed).

| model | file_type | prompt tokens (target hit) | chunk ids | load s | TTFT s median (min-max) | total s median (min-max) | tok/s median (min-max) | completion tokens | peak MiB | identical outputs |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen-q4 | 15 (Q4_K_M) | 495 (yes) | 2, 3 | 5.80 | 7.60 (7.55-7.89) | 19.50 (19.46-20.10) | 12.58 (12.28-12.63) | 150 (the max-token limit) | 1799 | yes |

### Run 2: `--target-prompt-tokens 1800` (CONFIRMED)

Result file: `results/bench_explain_20261209-112443.json` (not committed).

| model | file_type | prompt tokens (target hit) | chunk ids | load s | TTFT s median (min-max) | total s median (min-max) | tok/s median (min-max) | completion tokens | peak MiB | identical outputs |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen-q4 | 15 (Q4_K_M) | 979 (no) | 2, 3, 4, 5 | 3.00 | 15.16 (15.08-15.86) | 23.06 (22.98-24.38) | 12.40 (11.51-12.46) | 98 (median) | 1807 | yes |

The 1,800-token target was not reachable: all 4 section 3.1 chunks together
give 979 tokens, and the script does not pad.

### Derived (ESTIMATE)

- Prompt reading speed is about 65 tokens/s (495 / 7.60 = 65.1;
  979 / 15.16 = 64.6).
- At that speed, a full 1,800-token prompt would wait about 28 s for the
  first token (1800 / 65 = 27.7).

### Not measured

- The 1,800-token worst case was not measured (the longest prompt was 979
  tokens).
- This benchmark does not measure explanation quality.
- These are laptop numbers only. They are not phone numbers.

## Caveats

- Few runs (5 counted) on one machine. The spread is shown as min-max, which is
  not a confidence interval.
- One laptop only. These numbers don't predict phone speed; the phone numbers
  go in `docs/phone-test.md`.
- Check the quantization. The file name and label can be wrong, so confirm
  that the recorded GGUF `general.file_type` is a Q4 type. The script warns
  when a label says q4 but the file isn't Q4.
- Peak memory is the peak for the whole process. If several models run in one
  invocation, later models include earlier peaks. Run one model per
  invocation for clean memory numbers.
- Prompt token counts can differ between models because each model has its
  own tokenizer and chat template, so the chunk ids used can differ too.
- These are not accuracy results. Speed says nothing about whether an
  explanation is correct or faithful to the lesson.
