# Phone test: Samsung SM-M135FU (Exynos 850)

Measured by hand by Tomas in Termux, 2026-11-28 23:42 to 2026-11-29 00:27 (Africa/Nairobi, UTC+03:00).
Criterion 6 of CLAUDE.md Phase 1. Each setting was measured once. The 2.15 tokens/s sustained figure
is the mean of 16 separate one-run measurements of 128 tokens each, not a repeated measurement of one
setting.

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
  applied in the Nov 8 to 9 attempt (REPORTED, project notes). It was inspected on 2026-12-03; see
  "Patch" under How to repeat the measurements.

## Model (CONFIRMED)

- qwen2.5-1.5b-q4_k_m.gguf, 986048512 bytes, copied to ~/models. sha256
  183715c435899236895da3869489cc30ac241476b4971a20285b1a462818a5b4 equals the laptop file in
  environment.md (case-insensitive compare).
- llama-bench reports: qwen2 1.5B Q4_K - Medium, 934.69 MiB, 1.54 B params, CPU backend.

## Method

- Tool: llama-bench with -r 1 (one run per setting, so the "+/- 0.00" in its output carries no
  information). Flags as reported; commands not recorded (REPORTED, Tomas, from the phone session; the
  full commands are not recorded, see "How to repeat the measurements"): -p 64 -n 16 -t 4; then
  -t 2,4,6,8; then -p 512 -n 0 -t 8; then -p 512 -n 32 -t 8 with a 2-second sampler of
  /proc/<pid>/status; then a loop of 16 runs of -p 0 -n 128 -t 8.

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

## How to repeat the measurements

Checked on the phone by Tomas on 2026-12-03, after the runs.

### Build

- llama.cpp tag b12211 (the commit in Software), shallow clone, source tree ~/llama.cpp/llama.cpp
  (CONFIRMED, Tomas, 2026-12-03). The llama-bench version and compiler lines match Software.
- The cmake configure and make commands are not recorded.
- Values in build/CMakeCache.txt (CONFIRMED, Tomas, 2026-12-03): CMAKE_BUILD_TYPE Release; C and C++
  compilers are the Termux cc and c++; CMAKE_C_FLAGS and CMAKE_CXX_FLAGS empty; BUILD_SHARED_LIBS ON;
  GGML_NATIVE ON; GGML_OPENMP ON; GGML_LLAMAFILE ON; GGML_CPU_REPACK ON; GGML_LTO OFF;
  GGML_CPU_ARM_ARCH empty.

### Patch

- One uncommitted change in the build tree: ggml/src/ggml-cpu/ggml-cpu-impl.h (1 insertion, 1
  deletion, hunk at line 129) renames the local function vcvtnq_s32_f32 to ggml_local_vcvtnq_s32_f32
  (CONFIRMED, git diff, Tomas, 2026-12-03). The terminal garbled the line breaks in the pasted diff,
  so only the renamed line is certain.
- The change was never committed, and no patch file is in the phone's home folder (CONFIRMED,
  ls -la ~). The build.log from that build does not mention the function name (CONFIRMED, grep,
  Tomas).

### Binary pin

Files in ~/llama.cpp/llama.cpp/build/bin, from ls -l and sha256sum (CONFIRMED, Tomas, 2026-12-03).
All are dated 2026-11-09 (+0300). Six .so names are symlinks to .so.0 files: ls shows the size of the
link, not the library, so their library size is not recorded. sha256sum follows the link.

| file | date (2026-11-09) | size (bytes) | sha256 |
| --- | --- | --- | --- |
| llama-bench | 10:41:42 | 4556 | 82416c713157593b276d21df24a30f6dca21b45dba7d09f52c6b265509ee71bd |
| libllama-bench-impl.so | 10:41:41 | 363500 | 97d05b4db25ad2f1611da87e07486362bdd285f98ea41dc54d90c85feed51d1c |
| libllama-cli-impl.so | 10:40:24 | 240116 | a11d0a9a9267ca8c9f451cc84a75a1531c3fd584a06c7eca8655e15aefe904c4 |
| libllama-server-impl.so | 10:39:09 | 7993184 | 24c44a0780bfd4f65d9d3b1133fafd0b1db205c2a58e1f86d550688afddcf28f |
| libggml-base.so -> libggml-base.so.0 | 09:57:14 (link) | not recorded | 46062efe2a3b0d41ed8fc0ce8f60d1a2d6ef05e79ae30a61989e31315631bd0a |
| libggml-cpu.so -> libggml-cpu.so.0 | 09:59:57 (link) | not recorded | 17bbd9aaa19dcc33928b950d8d4e3609e0f43b2706455afc9d13acac31807a90 |
| libggml.so -> libggml.so.0 | 10:00:16 (link) | not recorded | be15786d7fbd9f7f524a2e776a09248c397c490624918386ffa15a761ecd0bef |
| libllama-common.so -> libllama-common.so.0 | 10:31:25 (link) | not recorded | e95ecf54a9b17b5f6e5bfab671a53261b5e647fc9e2c2787b505b03aa4108171 |
| libllama.so -> libllama.so.0 | 10:11:44 (link) | not recorded | 8e89110d62fd4a6993fc7fb86c376797940e377934eb5396578013c7326b6406 |
| libmtmd.so -> libmtmd.so.0 | 10:19:30 (link) | not recorded | 31018ac7f0f0fcd42a5dbc5451967e3367a26e171395bf48620d38823f31900a |

The ls line for libllama-bench-impl.so was cut off in the paste ("libllama-bench-impl.s"); the name is
taken from the sha256sum line.

### Versions

- Android 14, SDK 34; Termux 0.118.3 (F-Droid); compiler as in Software (CONFIRMED, Tomas,
  2026-12-03).
- `cmake --version` reported 4.4.5 on 2026-12-03 (CONFIRMED, Tomas). The cmake version at build time
  (Nov 9) is not recorded.

### Model file

- Path and size as in Model; full path ~/models/qwen2.5-1.5b-q4_k_m.gguf, copied on Nov 28
  (CONFIRMED, ls -la).

### Raw output files

- bench_ram.txt, hwm.txt and sustained.txt are in the phone's home folder, dated Nov 29. They are not
  in the repo (CONFIRMED, ls -la ~).

### Backup of raw files

- bench_ram.txt (522 bytes), hwm.txt (38 bytes) and sustained.txt (2160 bytes) were copied to the
  phone's shared storage, ~/storage/shared/Download/, on 2026-12-03 at 14:00 (CONFIRMED, Tomas, cp and
  ls -l). They are still not in the repo.

### Commands

The Termux shell history was not saved: ~/.bash_history was last written on Nov 3 and holds none of
the benchmark commands (CONFIRMED). The exact commands were not copied into this record.

Thread sweep:

Command not recorded.

pp512 runs:

Command not recorded.

VmHWM sampling:

Command not recorded.

16-run sustained loop:

Command not recorded.

## Not measured

Smaller or other quantised models; shorter prompts; first-token time measured directly; battery and
temperature; the Python tutor or llama-cpp-python on the phone; any 4 GB phone (do not claim 4 GB
support). What the Nov 29 checkpoint decided is not recorded in this file.
