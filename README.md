# STV Fuzzing Project

**Software Testing and Verification, ISTD, SUTD**

This project implements a coverage-guided fuzzer designed to automatically discover bugs in real-world software. The fuzzer generates test inputs, executes target programs, observes their behavior, and uses coverage feedback to steer future input generation toward unexplored program states. It supports both white-box (source code available) and black-box (binary-only) testing scenarios, and is designed to be reusable across all three fuzzing targets in this course.

---

## Table of Contents

1. [Project Structure](#project-structure)
2. [How the Fuzzer Works](#how-the-fuzzer-works)
3. [general\_fuzzers in Depth](#general_fuzzers-in-depth)
   - [core/](#core)
   - [executors/](#executors)
   - [utils/](#utils)
   - [g4\_files/](#g4_files)
4. [Fuzzing Targets](#fuzzing-targets)
5. [How to Run](#how-to-run)
6. [Experiment Logging and Research Questions](#experiment-logging-and-research-questions)
7. [Visualizing Results](#visualizing-results)
8. [Setup and Requirements](#setup-and-requirements)
9. [Contributors](#contributors)

---

## Project Structure

```
STV_Grp4/
├── general_fuzzers/            # Main fuzzer implementation
│   ├── core/
│   │   ├── fuzzer.py           # Fuzzer class and main loop
│   │   ├── config.py           # FuzzerConfig parameters
│   │   └── mutators.py         # SmartMutator, AntlrMutator, RadamsaMutator, CombinedMutator
│   ├── executors/
│   │   ├── default_executor.py # Subprocess-based executor for binaries and scripts
│   │   └── executor_child.py   # Executor Protocol interface
│   ├── utils/
│   │   ├── is_failure.py       # Oracle that decides whether an execution is a failure
│   │   ├── is_interesting.py   # Oracle that decides whether a result warrants further fuzzing
│   │   ├── assign_energy.py    # Assigns mutation count based on coverage contribution
│   │   ├── choose_next.py      # Selects the next seed from the queue
│   │   ├── blackbox_coverage.py# Coverage via output fingerprinting (binary targets)
│   │   ├── whitebox_coverage.py# Coverage via sys.settrace (Python script targets)
│   │   └── experiment_logger.py# CSV logging for all RQ metrics
│   ├── g4_files/               # ANTLR4 grammar files for each target
│   │   ├── json.g4
│   │   ├── IPv4.g4
│   │   ├── IPv6.g4
│   │   ├── cidrize.g4
│   │   └── default.g4
│   └── logs/                   # All fuzzer output logs
│       ├── per_seed_trace.csv
│       ├── run_summary.csv
│       └── plots/
├── g4_generator.py             # Grammar-based seed generation using Grammarinator
├── plot_rq_results.py          # Plots for RQ1 to RQ4
├── requirements.txt
├── json-decoder/               # Target 1: JSON decoder (white-box)
├── cidrize-runner/             # Target 2: Cidrize IP parser (black-box)
└── IPv4-IPv6-parser/           # Target 3: IPv4/IPv6 integer converter (black-box)
```

---

## How the Fuzzer Works

The fuzzer follows a coverage-guided feedback loop. Each iteration of the loop consists of four stages: seed selection, execution, coverage measurement, and mutation.

### 1. Seed Initialization

At startup, the fuzzer generates an initial seed queue by calling `generate_from_grammar()` in `g4_generator.py`. This function uses Grammarinator to process the supplied ANTLR4 `.g4` grammar file and generate 50 syntactically valid inputs. These seeds serve as the starting population for the fuzzer.

### 2. Seed Selection

Each iteration, `chooseNext()` selects which seed to fuzz next. Seeds that have previously produced more new branch coverage or new line coverage are scored higher and selected first. When no coverage data is available yet, selection falls back to simple FIFO order.

### 3. Execution and Coverage Measurement

The selected seed is passed to `DefaultExecutor.run()`, which launches the target program as a subprocess with the seed as a command-line argument. The result dictionary contains the exit code, stdout, stderr, and a timeout flag.

After each execution, the coverage tracker is updated:

- For **white-box targets** (Python scripts), `WhiteboxCoverage` uses Python's `sys.settrace` API to instrument every line executed inside the target module. It records which lines and which branch transitions were hit, comparing each run against the cumulative set of previously seen coverage.
- For **black-box targets** (compiled binaries), `BlackboxCoverage` does not have access to internal execution paths. Instead, it computes a fingerprint from the normalized exit code, stdout, and stderr of each run. Each unique fingerprint is treated as evidence of a distinct behavioral state.

### 4. Failure Detection

After every execution, `isFailure()` checks whether the result represents a bug. It returns true if any of the following conditions hold: the process exited with a negative exit code (indicating a signal-based crash), the execution timed out, the output contains the word "Exception", or the output contains one of the known bug-type strings such as `ValidityBug`, `InvalidityBug`, `PerformanceBug`, `FunctionalBug`, `BoundaryBug`, `ReliabilityBug`, `JSONDecodeError`, or `CidrizeError`.

### 5. Energy Assignment and Mutation

Seeds that contribute more new coverage receive higher energy, which controls how many mutations are generated from that seed in the current iteration. The `assignEnergy()` function computes:

- **White-box mode:** `energy = 5 + (new_branches * 12)`, capped at 50
- **Black-box mode:** `energy = 5 * (1 + log(unique_behaviors))`

For each unit of energy, the mutator is called once to produce a mutated variant of the seed. The mutant is executed, checked for failures, and checked for interesting behavior. If it is interesting (triggers new coverage) and the queue is not full, it is added to the seed queue for future exploration.

### 6. Stop Conditions

The fuzzer stops when any of the following is true: the seed queue becomes empty, the configured maximum number of iterations is reached (default 50), or the configured wall-clock time limit is exceeded.

---

## general\_fuzzers in Depth

### core/

#### `config.py` — FuzzerConfig

`FuzzerConfig` is a plain dataclass that holds all tunable parameters for the fuzzer. It is passed to the `Fuzzer` constructor and accessed throughout the main loop.

| Parameter | Default | Meaning |
|---|---|---|
| `max_input_size` | 1024 bytes | Seeds larger than this are skipped |
| `timeout` | 15 seconds | Per-execution subprocess timeout |
| `deduplicate` | True | Skip seeds already seen in `visited` |
| `max_iterations` | 50 | Maximum number of seed-processing iterations |
| `max_time_seconds` | None | Optional wall-clock time limit |
| `max_queue_size` | 100 | Maximum number of seeds allowed in the queue at once |

#### `fuzzer.py` — Fuzzer and fuzzer\_main

The `Fuzzer` class is the central orchestrator. Its constructor accepts the target program path, optional flags, a timeout, a grammar file, initial seeds, oracles, and a mutator type. It automatically decides whether to use white-box or black-box coverage based on the file extension of the target: `.py` files are treated as white-box Python scripts, while everything else is treated as a black-box binary.

The `fuzzer_main()` function wraps the `Fuzzer` class in the main loop. It initializes an `ExperimentLogger`, then repeatedly calls `chooseNext()` and `Fuzzer.run()` until a stop condition is met. After the loop, it prints a final summary, exports coverage data to CSV, and calls `ExperimentLogger.print_energy_table()` to display per-iteration energy assignments.

The `Fuzzer.run()` method handles a single seed. It checks the size and deduplication constraints, executes the seed, updates coverage, detects failures, then generates and tests all mutated variants according to the assigned energy.

For white-box targets, coverage is read from a file called `coverage_log.json` that the target script writes on each execution. The `_update_whitebox_from_log()` method reads this file, finds the log entry for the current seed by matching the seed string, computes the delta between the current entry and the previous cumulative entry, and stores those delta values in the coverage tracker's `seed_branch_counts` and `seed_line_counts` dictionaries.

#### `mutators.py` — SmartMutator, AntlrMutator, RadamsaMutator, CombinedMutator

All mutators implement the same `mutate(item) -> bytes` interface so they can be swapped in and out without changing any other code.

**SmartMutator** is the type-aware mutator designed specifically for this project. It first detects what kind of input it received (IPv4, IPv6, CIDR, or JSON) using regular-expression pattern matching, then applies one of four mutation strategies chosen at random:

- **Flag 1 (bit/byte flip):** Randomly flips a single bit, replaces a byte with a special value (0x00, 0xFF, 0x7F, etc.), or deletes a byte. This is the dumb baseline that works on any input regardless of type.
- **Flag 2 (boundary values):** Replaces a numeric field with an extreme value such as 0, 255, 256, -1, or 2^31-1. For JSON, it recursively traverses the parsed data structure and replaces a value with a boundary constant.
- **Flag 3 (structure break):** Produces structurally malformed inputs. For IPv4, this might remove an octet, duplicate one, introduce a non-numeric character, or swap the dot separator for another character. For JSON, it removes closing brackets, appends trailing commas, wraps the input in another object, creates deeply nested arrays, or injects null bytes.
- **Flag 4 (type confusion):** Replaces the entire input or a sub-value with something of a completely different type. For example, an IPv4 address might become `::1`, `null`, or `localhost`. A JSON value might become a boolean, an array, or `null`.

**AntlrMutator** operates at the grammar-tree level rather than the string level. It uses the supplied `.g4` grammar to build an ANTLR4 parser and lexer at runtime, then parses the input into a concrete syntax tree (CST). It applies one of five structural operations to the tree:

- **Replace:** Swaps a subtree node with another node of the same type from elsewhere in the tree.
- **Delete:** Removes a non-terminal node that has siblings, leaving the rest of the tree intact.
- **Duplicate:** Inserts a copy of a node immediately after itself in its parent's children list.
- **Hoist:** Replaces a node with one of its own children that shares the same rule type, effectively removing one level of nesting.
- **Splice:** Wraps a node in a copy of its parent while updating the inner reference, deepening the nesting.

After the tree operation, the mutator unparses the modified tree back to a string by concatenating all terminal tokens. If the input cannot be parsed (because it is already malformed), the mutator returns the input unchanged rather than crashing.

The `AntlrMutator` also contains a `_patch_g4()` method that rewrites character classes in the grammar (e.g. `[a-z]`) into explicit alternatives (e.g. `('a'|'b'|...|'z')`) to ensure compatibility with the ANTLR4 Python runtime.

**RadamsaMutator** is a thin wrapper around the `pyradamsa` library, which provides the Radamsa mutation-based fuzzer as a Python extension. It is kept as a baseline for comparison against the other mutators.

**CombinedMutator** randomly picks between `SmartMutator` and `AntlrMutator` on each call with a 50/50 probability. The two mutators are not chained because `SmartMutator` can produce structurally broken outputs that `AntlrMutator` would fail to parse. Running them independently avoids that failure mode.

---

### executors/

#### `executor_child.py` — Executor Protocol

Defines a simple `Protocol` interface with a single `run(inp) -> Any` method. Any class that implements this method is a valid executor. This allows the fuzzer to swap in alternative execution strategies (e.g. in-process, network, or file-based) without modifying the core loop.

#### `default_executor.py` — DefaultExecutor

`DefaultExecutor` runs the target program as a subprocess using Python's `subprocess.run`. It accepts a target program path, optional command-line flags, and a timeout. The input seed is passed as the last command-line argument.

If the target is a script (determined by the `is_script` flag), the executor prepends the appropriate interpreter to the command based on the file extension. Python files use `sys.executable`, shell scripts use `bash`, Ruby scripts use `ruby`, and so on.

The result dictionary returned by `run()` contains:
- `returncode` / `exit_code`: the process exit code (both keys point to the same value for compatibility)
- `stdout`: decoded standard output string
- `stderr`: decoded standard error string
- `timeout`: a boolean indicating whether the process was killed due to timeout
- `command`: the full command list that was executed

---

### utils/

#### `is_failure.py`

A single function `isFailure(result)` that takes the result dictionary from the executor and returns `True` if the execution represents a bug. It checks for:

1. A negative exit code, which indicates the process was killed by a signal (e.g. SIGSEGV, SIGABRT).
2. A timeout flag set to `True`.
3. The word "Exception" appearing anywhere in stdout or stderr.
4. Any of the known bug-type keywords: `ValidityBug`, `InvalidityBug`, `InvalidCidrFormatError`, `PerformanceBug`, `FunctionalBug`, `BoundaryBug`, `ReliabilityBug`, `JSONDecodeError`, and `CidrizeError`. These strings are emitted by the target programs when they detect a seeded bug.

#### `is_interesting.py`

Contains two oracle implementations. `isInteresting()` is the original oracle that checks for a `COVERED_LINES:` prefix in stderr, which some target programs emit to report which lines were executed. If the reported lines include any line not previously seen, the oracle returns `True`.

`make_coverage_oracle()` is a factory that creates a closure over a `BlackboxCoverage` or `WhiteboxCoverage` instance. The returned oracle calls `coverage_tracker.update()` and returns whatever that method returns (which is `True` when the result triggers a new fingerprint). This is the oracle actually used during fuzzing when a coverage tracker is present.

#### `assign_energy.py`

`assignEnergy(seed, coverage_tracker)` decides how many mutations to generate from a given seed in the current iteration. Seeds that contributed more new branch coverage get more mutations, since they indicate that the seed is exploring a previously unseen region of the program's behavior.

In white-box mode, the function reads the `seed_branch_counts` dictionary on the `WhiteboxCoverage` tracker, which stores how many new branches the seed revealed the last time it was executed. The energy formula is `5 + (new_branches * 12)`, capped at a maximum of 50.

In black-box mode, the function reads the same dictionary on the `BlackboxCoverage` tracker, which stores how many unique output fingerprints the seed has triggered. The energy formula is `5 * (1 + log(unique_behaviors))`, which grows more slowly to avoid over-investing in a single seed.

The minimum energy is always 1, so every seed gets at least one mutation attempt.

#### `choose_next.py`

`chooseNext(queue, coverage_tracker)` selects the best seed from the queue for the next iteration. It scores each seed using a tuple of `(branch_score, line_score)`, where `branch_score` is the number of unique behaviors or new branches the seed has triggered and `line_score` is the number of new lines it has triggered. The seed with the highest score is selected. When scores are equal, earlier seeds in the queue (FIFO order) are preferred. If no coverage tracker is present, the function simply pops and returns the first element.

#### `blackbox_coverage.py`

`BlackboxCoverage` tracks how many distinct behavioral states the fuzzer has observed across all executions. Since there is no access to the program's internal state for binary targets, the tracker approximates behavior by fingerprinting the output of each execution.

The fingerprint is computed as a hash of the normalized exit code, a timeout flag, and the normalized stdout and stderr. Normalization strips lines that echo the input back, replaces all numbers and hex values with placeholders, and collapses whitespace. This prevents trivial variations (such as the input value appearing in the output) from generating spurious new fingerprints.

Every new fingerprint is logged with a timestamp, a description of the result, the input that triggered it, and a running hit count. The log is available as an in-memory list (`behavior_log`) and can be exported to a CSV file. Summary statistics (total executions, unique behaviors, elapsed time, and throughput) are printed after every execution.

#### `whitebox_coverage.py`

`WhiteboxCoverage` tracks line and branch coverage inside the target Python module using `sys.settrace`. The filter keyword (e.g. `"buggy_json"`) limits tracing to files whose path contains that substring, so only the target module is instrumented and not the fuzzer itself.

Line coverage is accumulated in `lines_hit`, a dictionary mapping filenames to sets of line numbers that have been executed at least once across all runs. Branch coverage is tracked by recording transitions between consecutive lines: whenever execution moves from line A to line B and line A is a branch point (an `if`, `for`, `while`, `try`, or similar statement), the pair `(A, B)` is added to `branches_hit`.

The class maintains both a cumulative view across all runs and a per-run view (`_run_lines_hit`, `_run_branches_hit`) that is cleared at the start of each execution. The per-run view is used to compute deltas for energy assignment and seed scoring.

The `report()` method prints a table showing how many lines and branches were hit out of the total number of executable lines and static branch edges in each file.

Coverage data can be persisted to a JSON file using `save()` and reloaded across sessions using `load()`. The `log_seed_coverage()` method appends a structured entry to `coverage_log.json` after each execution, which the main fuzzer loop reads back to update the tracker's delta counts.

#### `experiment_logger.py`

`ExperimentLogger` records all fuzzer activity to two CSV files in `general_fuzzers/logs/`:

**`per_seed_trace.csv`** has one row per iteration and records: the run ID, timestamp, target program, mutator type, iteration number, elapsed time, a preview of the seed, queue size, number of captured failures, number of new failures in that iteration, unique behaviors discovered so far, total executions, branch delta, line delta, energy assigned, and timing breakdowns for generation and execution.

**`run_summary.csv`** has one row per complete fuzzer run and records: run ID, start and end times, target, script/binary mode, mutator, grammar file, flags, configuration parameters, total iterations, elapsed time, total failures, unique behaviors, total executions, time to first failure, stop reason, and throughput in executions per second.

Each run is assigned a UUID so that multiple runs against the same target can be distinguished and compared. The logger also prints an energy table at the end of every run showing the energy assigned at each iteration along with the branch and line deltas that drove that assignment.

---

### g4\_files/

Each `.g4` file is an ANTLR4 grammar that defines the structure of valid inputs for one target. These grammars serve two purposes: they are used by `g4_generator.py` (via Grammarinator) to generate the initial seed population, and they are used by `AntlrMutator` to parse inputs into syntax trees for structural mutation.

| File | Grammar Name | Purpose |
|---|---|---|
| `json.g4` | JSON | Full JSON value grammar: objects, arrays, strings, numbers, booleans, and null. Strings support Unicode escapes and standard escape sequences. |
| `IPv4.g4` | IPv4 | Strict IPv4 grammar. Each octet is constrained to the range 0 to 255 using explicit alternatives in the INT rule. |
| `IPv6.g4` | IPv6 | IPv6 grammar for 16-bit hexadecimal groups separated by colons. |
| `cidrize.g4` | CIDR | CIDR notation grammar combining an IPv4 address with a slash and a numeric prefix length. |
| `default.g4` | Default | Fallback grammar used when no grammar file is specified. |

---

## Fuzzing Targets

### Target 1: JSON Decoder (White-box)

The JSON decoder target is a Python script located at `json-decoder/json-decoder-main/target_decoder_stv.py`. It exercises a buggy Python JSON decoder (`buggy_json/decoder_stv.py` and `buggy_json/scanner_stv.py`) against Python's reference `json` module. The script accepts a JSON string as a command-line argument, decodes it with both implementations, and reports discrepancies as bugs.

Since the target is a Python script, `WhiteboxCoverage` is used. The target writes cumulative coverage data to `coverage_log.json` on each run, which the fuzzer reads to compute per-seed branch and line deltas.

**Input format:** A stringified JSON value, e.g. `{"name":"Alice","age":30}` or `[1, null, true]`

**Grammar:** `general_fuzzers/g4_files/json.g4`

**Flags:** `--show-coverage --str-json`

### Target 2: Cidrize (Black-box)

The Cidrize runner is a compiled binary located at `cidrize-runner/cidrize-runner-main/bin/`. It calls the `cidrize` library to parse IP address inputs in various formats (plain IPs, CIDR ranges, wildcard patterns) and converts them to `netaddr` objects. The binary reports structured bug types in its output when it detects invalid or unexpected behavior.

Since the binary is not a Python script, `BlackboxCoverage` is used. The fuzzer observes behavioral diversity through output fingerprinting.

**Input format:** IPv4 addresses, CIDR ranges (e.g. `192.0.2.0/24`), ranges (e.g. `192.0.2.1-10`), or wildcard patterns (e.g. `192.0.2.*`)

**Grammar:** `general_fuzzers/g4_files/cidrize.g4`

**Flags:** `--func cidrize --ipstr`

### Target 3: IPv4 and IPv6 Parser (Black-box)

The IPv4 and IPv6 parser binaries are located at `IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin/`. Each binary takes an IP address string and converts it to its integer representation (32-bit for IPv4, 128-bit for IPv6). Both are black-box targets with no source code instrumentation available.

**Input format for IPv4:** dotted-decimal notation, e.g. `192.168.1.1`

**Input format for IPv6:** colon-separated hexadecimal groups, e.g. `2001:db8::1`

**Grammar for IPv4:** `general_fuzzers/g4_files/IPv4.g4`

**Grammar for IPv6:** `general_fuzzers/g4_files/IPv6.g4`

**Flag:** `--ipstr`

---

## How to Run

### Prerequisites

The fuzzer targets Linux binaries for Cidrize and the IPv4/IPv6 parsers, so those targets must be run inside a Linux environment. On macOS or native Linux this works directly. On Windows, use WSL (Windows Subsystem for Linux) as described below.

**Python version:** Python 3.11 is required. Other versions may work but have not been tested.

### Setting up on Windows (WSL)

Open PowerShell as Administrator and install WSL:

```powershell
wsl --install
```

This installs Ubuntu by default. Once the installation is complete, open the Ubuntu terminal from the Start menu. All commands from this point onward should be run inside that WSL terminal, not in PowerShell or CMD.

Navigate to your project directory from inside WSL. If your project lives on the Windows C drive, it is accessible under `/mnt/c/`:

```bash
cd "/mnt/c/Users/<your-username>/path/to/STV_Grp4"
```

Install Python 3.11 inside WSL if it is not already present:

```bash
sudo apt update && sudo apt install python3.11 python3.11-venv python3.11-pip -y
```

Create and activate a virtual environment:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

### Setting up on macOS or Linux

Make sure Python 3.11 is installed. On macOS with Homebrew:

```bash
brew install python@3.11
```

Create and activate a virtual environment:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

### Installing dependencies (all platforms)

With the virtual environment active, install all dependencies:

```bash
pip install -r requirements.txt
```

You also need the ANTLR4 command-line tool available on your PATH for the `AntlrMutator` to compile grammars at runtime. It is included in `requirements.txt` as `antlr4-tools`, so it will be installed automatically. If you need to install it manually:

```bash
pip install antlr4-tools
```

### Running the Fuzzer Interactively

The fuzzer module can be launched directly. It will prompt you for all required parameters:

```bash
PYTHONPATH=$PYTHONPATH:json-decoder/json-decoder-main python -m general_fuzzers.core.fuzzer
```

The prompts will ask for:
1. Path to the target program
2. Whether it is a binary (`b`) or a script (`s`)
3. Optional command-line flags for the target (space-separated)
4. Execution timeout in seconds (default 2.0)
5. Path to the grammar file
6. Optional initial seeds (space-separated)
7. Mutator type: `radamsa`, `antlr`, or `smart` (default `antlr`)

### Target-Specific Commands

Below are the exact inputs to provide at the prompts for each target.

**JSON Decoder (white-box):**

```
Target program  : json-decoder/json-decoder-main/target_decoder_stv.py
Type            : s   (script)
Flags           : --show-coverage --str-json
Timeout         : 2.0
Grammar file    : general_fuzzers/g4_files/json.g4
Initial seeds   : {"name":"Alice","age":30} {"key":"\b"} {"key": "ሴ"}
Mutator type    : antlr
```

**IPv4 Parser (black-box, Linux):**

```
Target program  : IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin/linux-ipv4-parser
Type            : b   (binary)
Flags           : --ipstr
Grammar file    : general_fuzzers/g4_files/IPv4.g4
Mutator type    : smart
```

**IPv6 Parser (black-box, Linux):**

```
Target program  : IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin/linux-ipv6-parser
Type            : b   (binary)
Flags           : --ipstr
Grammar file    : general_fuzzers/g4_files/IPv6.g4
Mutator type    : smart
```

**Cidrize (black-box, Linux):**

```
Target program  : cidrize-runner/cidrize-runner-main/bin/linux-cidrize-runner
Type            : b   (binary)
Flags           : --func cidrize --ipstr
Grammar file    : general_fuzzers/g4_files/cidrize.g4
Mutator type    : smart
```

> **Windows note:** Replace the Linux binary paths with the corresponding `.exe` files under the `bin/` directories for each target.

---

## Experiment Logging and Research Questions

Every fuzzer run appends structured data to two CSV files in `general_fuzzers/logs/`. These files accumulate data across multiple runs, so you can compare different configurations side by side.

### per\_seed\_trace.csv

One row per iteration. Useful for plotting coverage growth over time and understanding energy allocation decisions. Key columns:

- `run_id`: UUID identifying this specific run
- `target`: the target program path
- `mutator`: which mutator was used
- `iteration`: the iteration number within this run
- `elapsed_seconds`: wall-clock time since the run started
- `unique_behaviors`: how many distinct behavioral fingerprints have been observed so far
- `branch_delta` and `line_delta`: how much new coverage the current seed contributed
- `energy`: how many mutations were generated from this seed
- `generation_seconds` and `execution_seconds`: timing breakdowns per iteration

### run\_summary.csv

One row per complete run. Useful for comparing overall effectiveness across mutator types and targets. Key columns:

- `captured_failures`: total number of unique failure inputs found
- `time_to_first_failure_seconds`: how long it took to find the first bug
- `unique_behaviors`: total distinct behavioral fingerprints observed
- `total_executions`: total number of subprocess calls made
- `throughput_exec_per_sec`: average execution rate
- `stop_reason`: why the fuzzer stopped (queue empty, max iterations, or time limit)

### Research Questions

The CSV data directly supports the four research questions evaluated in this project:

- **RQ1 (Effectiveness):** How many unique behaviors does the fuzzer discover over time? Plot `unique_behaviors` against `elapsed_seconds` from `per_seed_trace.csv`.
- **RQ2 (Efficiency):** How fast does the fuzzer find its first failure, and how expensive is each test? Read `time_to_first_failure_seconds`, `avg_generation_seconds`, and `avg_execution_seconds` from `run_summary.csv`.
- **RQ3 (Baseline Comparison):** How does each mutator compare on total failures found? Compare `captured_failures` grouped by `mutator` and `target`.
- **RQ4 (Stability):** Are results consistent across repeated runs of the same configuration? Compare `captured_failures` and `unique_behaviors` across multiple rows with the same `target` and `mutator`.

---

## Visualizing Results

`plot_rq_results.py` reads the two CSV log files and generates four plots saved to `general_fuzzers/logs/plots/`.

```bash
python plot_rq_results.py
```

The four generated plots are:

- **RQ1\_Effectiveness.png:** A line chart showing averaged unique behaviors over time for each fuzzer configuration. Each configuration is identified by its mode (whitebox/blackbox) and mutator type.
- **RQ2\_Efficiency.png:** A table image showing the mean time to first failure, mean generation time, and mean execution time per configuration.
- **RQ3\_Comparison.png:** A grouped bar chart showing mean captured failures per target for each configuration.
- **RQ4\_Stability\_\*.png:** One dual-axis bar chart per target per configuration, showing unique crashes (left axis) and interesting tests (right axis) across successive runs to assess reproducibility.

---

## Setup and Requirements

The main dependencies are listed in `requirements.txt`. Key libraries used by the fuzzer are:

| Library | Purpose |
|---|---|
| `antlr4-python3-runtime` | Parsing inputs into concrete syntax trees for AntlrMutator |
| `grammarinator` | Generating initial seed populations from `.g4` grammar files |
| `pyradamsa` | Radamsa mutation baseline via Python bindings |
| `pandas` and `numpy` | Loading and processing CSV log files in plot_rq_results.py |
| `matplotlib` | Generating the RQ result plots |

Install everything with:

```bash
pip install -r requirements.txt
```

The ANTLR4 command-line tool must also be installed separately and available on your `PATH` for `AntlrMutator` to compile grammars at runtime. On most systems:

```bash
pip install antlr4-tools
```

---

## Bug Types

The fuzzer looks for the following bug types, which are reported as tagged strings in the target programs' output:

| Bug Type | Meaning |
|---|---|
| `InvalidityBug` | Input is syntactically invalid according to the specification |
| `ValidityBug` | Input is syntactically valid but semantically incorrect |
| `PerformanceBug` | Input causes an unexpectedly slow execution |
| `FunctionalBug` | The program produces a semantically wrong result |
| `BoundaryBug` | Input at the edge of a valid range causes incorrect behavior |
| `ReliabilityBug` | The program crashes or terminates abnormally |
| `JSONDecodeError` | The buggy JSON decoder raises an exception the reference implementation does not |
| `CidrizeError` | The Cidrize target reports an internal parsing error |

---

## Contributors

STV Group 4, Software Testing and Verification, ISTD, SUTD

- Asli Robin Rufo (1007212)
- Ernest Tan Wei Yan (1006883)
- Foo Chuan Tian (1006854)
- James Bryan Budiono (1007150)
- Magnus Yunus (1008475)

---

## License

This project was created for educational purposes as part of the STV course at SUTD.
