# hc5 - The fastest TS type checker

Most attempts to speed up TypeScript start with rewriting it in Go or Rust. But the real opportunity lies in rethinking how the whole thing works.

My idea is that real performance comes from better architecture, knowing how the entire stack works, from the hardware to the operating system, and designing every layer of the system to work together.

That's what hc5 is built around.

[Quick start](#quick-start) · [Benchmarks](#typescript-type-checker-benchmarks) · [Memory](#peak-ram-usage) · [Accuracy](#diagnostic-accuracy) · [Reproduce](#reproduce-the-results)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/charts/highlights-dark.svg">
  <img src="results/charts/highlights-light.svg" width="100%" alt="13.5× geometric mean speedup and up to 89% less peak RAM versus TypeScript 7. Diagnostic codes and locations matched in 200 of 200 cases.">
</picture>

hc5 beat TypeScript 7.0.2, Bun and tsrs on **all five projects** we tested. On VS Code, a full check took **593 ms** with hc5 and **7.30 s** with TypeScript. After a single-file edit, `hc5 --fast` took **20.3 ms**.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/charts/vscode-dark.svg">
  <img src="results/charts/vscode-light.svg" width="100%" alt="VS Code median times in milliseconds. hc5 --fast 20.3 after one edit, hc5 593, Bun 1,139, tsrs 1,964, TypeScript 7 7,302.">
</picture>

## TypeScript type checker benchmarks

The green figures compare one-off hc5 checks with TypeScript 7.0.2. The blue-green bars show `hc5 --fast` edit times and daemon memory. Each project has its own scale. Shorter bars are better.

### Check time

hc5 was **13.5× faster** than TypeScript 7.0.2 by geometric mean. Speedups ranged from **9.1×** on React to **20.6×** on the t3code server. Each result uses the median of five runs.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/charts/time-dark.svg">
  <img src="results/charts/time-light.svg" width="100%" alt="Median check times. hc5 speedups over TypeScript 7 were 9.1× on React, 15.8× on the webpack library, 12.3× on VS Code, 12.1× on Supabase Studio and 20.6× on the t3code server. hc5 --fast edit medians ranged from 7.7 to 117.4 ms.">
</picture>

<details>
<summary>Check times in milliseconds, including hc5 --fast</summary>

| Project | hc5 | hc5 `--fast` (edit) | TypeScript 7 | bun `--check` | tsrs | Speedup vs TS7 |
|:---|---:|---:|---:|---:|---:|---:|
| react-vite | **27.9** | 39.2 | 254.8 | 68.5 | 81.1 | **9.1×** |
| webpack library | **108.4** | 7.7–117.4 | 1,709.1 | 571.9 | 353.8 | **15.8×** |
| VS Code | **592.9** | 20.3 | 7,301.6 | 1,139.3 | 1,964.2 | **12.3×** |
| Supabase Studio | **342.5** | 26.6 | 4,152.7 | 666.2 | 1,121.5 | **12.1×** |
| t3code server | **392.1** | 17.7 | 8,070.3 | 881.0 | 1,442.9 | **20.6×** |

The webpack edit range spans three [individual edits](#incremental-type-checking). [Raw timings](results/benchmark.json)

</details>

### Peak RAM usage

hc5 used **73% to 89% less peak RAM** than TypeScript 7. The largest saving came on the t3code server, where peak usage fell from **6,430 MiB** to **713 MiB**.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/charts/memory-dark.svg">
  <img src="results/charts/memory-light.svg" width="100%" alt="Median peak RAM. hc5 used 72.6% to 88.9% less memory than TypeScript 7 across five projects. The hc5 --fast daemon peaked at 1,851.1 MiB on VS Code.">
</picture>

<details>
<summary>Peak resident set size in MiB, including the hc5 daemon</summary>

| Project | hc5 | hc5 `--fast` (daemon) | TypeScript 7 | bun `--check` | tsrs |
|:---|---:|---:|---:|---:|---:|
| react-vite | **91.1** | 91.0 | 499.1 | 212.0 | 167.5 |
| webpack library | **331.3** | 334.4 | 1,210.4 | 521.6 | 399.6 |
| VS Code | **1,709.2** | 1,851.1 | 9,150.6 | 2,374.5 | 2,889.0 |
| Supabase Studio | **683.5** | 694.0 | 4,562.5 | 1,270.7 | 1,407.2 |
| t3code server | **713.2** | 763.9 | 6,429.9 | 1,145.6 | 1,801.5 |

For hc5 `--fast`, we measured the daemon from startup through one check, excluding the separate client. [Raw memory samples](results/ram.json)

</details>

### Incremental type checking

With `hc5 --fast`, the VS Code edit took **20.3 ms** and the t3code edit took **17.7 ms**. A fresh check was faster for React and webpack’s `comparators.js`. The other two webpack edits took under 10 ms each.

<details>
<summary>All seven edits and unchanged checks in milliseconds</summary>

| Project | Edited file | No change | One edit |
|:---|:---|---:|---:|
| react-vite | `index.tsx` | 4.2 | **39.2** |
| webpack library | `comparators.js` | 4.0 | **117.4** |
| webpack library | `formatSize.js` | 4.0 | **7.7** |
| webpack library | `binarySearchBounds.js` | 4.0 | **8.0** |
| VS Code | `accessibilityStatus.ts` | 12.9 | **20.3** |
| Supabase Studio | `keys.ts` | 15.7 | **26.6** |
| t3code server | `AssetAccess.ts` | 6.2 | **17.7** |

Each [test edit](benchmarks/fixtures/edits.json) introduces a type error. We time the check after saving, then restore the file.

</details>

## Quick start

The bundled binary runs on macOS with Apple Silicon. It needs neither Node.js nor Rust.

Verify and install it from your hc5 checkout.

```sh
shasum -a 256 -c bin/SHA256SUMS
mkdir -p "$HOME/.local/bin"
install -m 755 bin/hc5 "$HOME/.local/bin/hc5"
export PATH="$HOME/.local/bin:$PATH"
```

In your TypeScript project, install its dependencies as usual, then run a one-off check.

```sh
hc5 -p tsconfig.json --noEmit
```

For repeated checks, use `--fast`. The first run starts a local daemon. Run the same command after each edit to reuse the loaded project.

```sh
hc5 -p tsconfig.json --noEmit --fast
```

Stop the daemon with `hc5 -p tsconfig.json --noEmit --daemon-stop`. Keep your existing build step for emitting JavaScript.

## Diagnostic accuracy

On the five benchmark projects, both hc5 modes printed exactly the same diagnostics as TypeScript 7.0.2, down to the wording and order.

In a separate suite of **200 cases** across seven repositories, both modes matched every diagnostic by file, line, column, severity and error code, including duplicate counts. **186 cases** had byte-identical output. The other [14 differed in wording](results/verification.json).

<details>
<summary>Diagnostic counts on the five benchmark projects</summary>

| Project | hc5 | hc5 `--fast` | TS 7.0.2 | bun `--check` | tsrs |
|:---|---:|---:|---:|---:|---:|
| react-vite | 0 | 0 | 0 | 0 | 0 |
| webpack library | 680 | 680 | 680 | 666 | 667 |
| VS Code | 0 | 0 | 0 | 0 | 10 |
| Supabase Studio | 1 | 1 | 1 | 1 | 10 |
| t3code server | 5 | 5 | 5 | 5 | 6 |

The runner compares the complete output from both hc5 modes with TypeScript, including messages and ordering. The other checkers were Bun 1.4.4 and tsrs 7.1.0-beta.tsrs6. [Exact commands](benchmarks/checks.py) · [Pinned versions](benchmarks/package.json)

</details>

<details>
<summary>Planted errors and edit sequences by repository</summary>

| Suite | Cases | Matching codes and locations | Identical output |
|:---|---:|---:|---:|
| croner | 35 | 35 | 26 |
| defu | 18 | 18 | 18 |
| jose | 29 | 29 | 29 |
| ky | 28 | 28 | 27 |
| p-queue | 33 | 33 | 33 |
| pathe | 21 | 21 | 21 |
| react-vite | 36 | 36 | 32 |
| **Total** | **200** | **200** | **186** |

The suite includes seven clean baselines, 153 individual mutations and 40 steps in multi-file edit sequences. TypeScript reported errors for 149 individual mutations. Neither TypeScript nor hc5 reported errors for the other four.

[Browse the test cases](benchmarks/fixtures/mutations) · [Inspect diagnostic differences](results/verification.json)

</details>

## Reproduce the results

The benchmark scripts require Python 3.10+, Node.js 24, npm and at least 20 GB of free space on an Apple Silicon Mac. Run one command at a time from the hc5 checkout. The first run downloads the [pinned projects](benchmarks/fixtures/projects.json) and tools.

| Measure | Command | Local results |
|:---|:---|:---|
| Check time and edit latency | `./benchmark.sh` | `.cache/benchmark.json` |
| Peak memory | `./benchmark.sh --ram` | `.cache/ram.json` |
| Diagnostic accuracy | `./verify.sh` | `.cache/verification.json` |

Use `./verify.sh --strict` to require byte-identical diagnostic text. It flags the 14 known wording differences in this build.

Run `python3 benchmarks/charts.py` to rebuild the charts from the [checked-in results](results). To chart your own measurements, copy the three JSON files from `.cache/` into `results/` first.

<details>
<summary>Measurement method and project scope</summary>

- We ran the benchmarks on an Apple M5 Pro with macOS 26.6.2 on December 15, 2026.
- The scripts verify the binary’s SHA-256 and install dependencies with lifecycle scripts disabled.
- Each checker gets one warmup followed by five rounds in rotating order. Timings include process startup and output capture. TypeScript and tsrs run with incremental compilation disabled.
- Memory is measured separately using macOS `/usr/bin/time -l`. For hc5 `--fast`, one warmup precedes five fresh daemon launches per project.
- Two daemon warmups precede seven unchanged checks. Each single-file edit runs five times, with a checked revert between samples. TypeScript must report an additional TS2322. Both hc5 modes must match its output on the original and edited inputs.
- React uses Bulletproof React’s Vite app with the [npm lockfile](benchmarks/fixtures/locks/react-vite.json) and obsolete `baseUrl` removed. VS Code uses the full checkout. Supabase and t3code use the Studio and server configs respectively.

</details>

## Why isn’t hc5 open source?

Maybe one day. For now, with everyone saying AI has solved software engineering, I’ll leave this one as an exercise for your favorite AI coding agent.

Think of it as a long-term AI eval. The first agent to beat hc5 from scratch gets bragging rights.

---

hc5 is distributed as a compiled binary. The embedded TypeScript library declarations are covered by the [TypeScript license](licenses/TypeScript-LICENSE) and [notices](licenses/NOTICE.txt).
