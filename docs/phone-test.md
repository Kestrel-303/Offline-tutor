# Phone test: Samsung SM-M135FU (Exynos 850)

Measured by hand by Tomas in Termux, 2026-11-28 23:42 to 2026-11-29 00:27 (Africa/Nairobi, UTC+03:00).
Criterion 6 of CLAUDE.md Phase 1. All figures are single runs.

## Device (CONFIRMED)

- Model SM-M135FU; board universal3830; cpuinfo Hardware line: "Samsung M13 SWA INS 00 board based on
  EXYNOS850"; 8 processors.
- ABI list armeabi-v7a,armeabi; uname -m armv8l: 32-bit Android userland.
- RAM total 5712 MB; swap 6143 MB. Available RAM before the runs, from free -m: 2358, 1986, 2193 and
  2269 MB (used 3.4 to 3.7 GB; background load unknown). That other apps or services were running is
  an inference from the used figure, not observed (ESTIMATE).
- Battery percentage and temperature were not recorded. Whether the charger stayed plugged in and all
  other apps were closed was asked for but not confirmed (REPORTED).

## Software

- llama.cpp 0.9.0-dev (build 1, commit 7d7f028), built with Clang 21.1.8 for Android armv8l in Termux,
  binaries in ~/llama.cpp/llama.cpp/build/bin (CONFIRMED, llama-cli --version and find).
- The build log ends with llama-cli and llama-bench at 100% and contains no line with "error"
  (CONFIRMED, tail and grep). The patch for the duplicate function vcvtnq_s32_f32 on 32-bit ARM was
  applied in the Nov 8 to 9 attempt (REPORTED, project notes; the patch was not re-inspected).

## Model (CONFIRMED)

- qwen2.5-1.5b-q4_k_m.gguf, 986048512 bytes, copied to ~/models. sha256
  183715c435899236895da3869489cc30ac241476b4971a20285b1a462818a5b4 equals the laptop file in
  environment.md (case-insensitive compare).
- llama-bench reports: qwen2 1.5B Q4_K - Medium, 934.69 MiB, 1.54 B params, CPU backend.

## Method

- Tool: llama-bench with -r 1 (one run per setting, so the "+/- 0.00" in its output carries no
  information). Commands as run (paths shortened): -p 64 -n 16 -t 4; then -t 2,4,6,8; then -p 512 -n 0
  -t 8; then -p 512 -n 32 -t 8 with a 2-second sampler of /proc/<pid>/status; then a loop of 16 runs of
  -p 0 -n 128 -t 8.

## Results (CONFIRMED, tokens per second)

Thread sweep, pp64 (prompt processing) and tg16 (generation):

| threads | pp64 | tg16 |
| --- | --- | --- |
| 2 | 1.41 | 0.95 |
| 4 | 2.80 | 1.82 |
| 6 | 4.15 | 2.58 |
| 8 | 5.04 | 2.55 |

First run at 4 threads: pp64 2.71, tg16 1.77.

Prompt of 512 tokens at 8 threads: pp512 5.05 (first run) and 4.81 (second run); tg32 in the second
run 2.00.

Peak memory, second pp512 run: VmHWM 1071892 kB, VmRSS 963860 kB (last sample before the process
exited; includes the memory-mapped model file; sampled every 2 seconds).

Sustained generation, 16 runs of 128 tokens at 8 threads, about one run per minute, 00:10:44 to the
start of the last run at 00:26:09 (tokens per second, in order): 2.10, 2.17, 2.35, 2.35, 2.11, 2.11,
2.23, 2.23, 2.10, 2.15, 2.11, 2.17, 2.17, 2.12, 2.21, 1.69.

Computed from these values (ESTIMATE, arithmetic only): mean of all 16 = 2.15; mean of runs 1 to 15 =
2.18; run 16 is 1.69. No clear trend in runs 1 to 15 (mean of runs 1 to 5 = 2.22, of runs 11 to
15 = 2.16). One low final run cannot show whether it is
throttling or background activity.

## What this means (ESTIMATE, arithmetic only)

- Time before the first token for a 512-token prompt at 4.81 to 5.05 tokens/s: about 100 to 106 s
  (101 s from the 5.05 run, 512 / 5.05; 106 s from the 4.81 run, 512 / 4.81). First token was not
  timed directly.
- A 100-token answer at the sustained rate of 2.15 tokens/s (mean of the 16-run loop): about 47 s
  after the prompt (100 / 2.15). Short-run values, shown separately and not used for planning: tg16
  2.55 to 2.58 tokens/s (8 and 6 threads).
- Targets in decisions.md (first token about 10 s, a full short answer about 15 s) are proposed, not
  confirmed. This build and model are far above them: interactive replies are not practical on this
  phone with this model.
- The 512-token prompt in the benchmark stands in for the real tutor prompt (about 500 tokens in the
  plan in decisions.md). The real prompt length from build_explain_prompt is not yet measured, and
  llama-bench uses synthetic prompt tokens, not the tutor's real prompt (REPORTED, Ezana's review). A
  64-token prompt would take about 13 s at the measured 5.04 tokens/s (ESTIMATE: 64 / 5.04).
- For context only: the laptop run of Oct 31 gave 13.06 tokens/s with llama-cpp-python on a prompt of
  about 40 to 50 tokens, a different method (REPORTED, decisions.md). Not a like-for-like comparison.
- The decisions.md gate says: if no model gets a usable speed, the model becomes optional. It is not
  triggered yet, because only this one model was tested on the phone. A smaller model is untested (see
  Not measured). One untested option is a tutor that returns stored, verified explanations and needs
  no model. Nothing like it has been built or tested.

## Not measured

Smaller or other quantised models; shorter prompts; first-token time measured directly; battery and
temperature; the Python tutor or llama-cpp-python on the phone; any 4 GB phone (do not claim 4 GB
support). What the Nov 29 checkpoint decided is not recorded in this file.
