import csv
from datetime import datetime
import os
import sys
import time
import json
from pathlib import Path
import traceback
from .config import FuzzerConfig
from ..executors.default_executor import DefaultExecutor
from ..utils.is_interesting import isInteresting, make_coverage_oracle
from ..utils.is_failure import isFailure
from ..utils.choose_next import chooseNext
from ..utils.assign_energy import assignEnergy
from ..utils.blackbox_coverage import BlackboxCoverage, _fmt_time
from ..utils.whitebox_coverage import WhiteboxCoverage
from ..utils.experiment_logger import ExperimentLogger
from .mutators import RadamsaMutator, AntlrMutator, SmartMutator
from g4_generator import generate_from_grammar

_WHITEBOX_LOG = "coverage_log.json"
SCRIPT_INTERPRETERS = {
    ".py":  [sys.executable],
    ".sh":  ["bash"],
    ".rb":  ["ruby"],
    ".js":  ["node"],
    ".pl":  ["perl"],
    ".php": ["php"],
}

class Fuzzer:
    def __init__(self, targetProgram, is_script=False, flags=None, timeout=2.0, config=None, g4file=None, initialSeeds=None, failureOracle=isFailure, interestingOracle=isInteresting, coverageTracker=None, mutator_type="antlr", bugfile="bug_inputs.csv"):
        self.config = config if config else FuzzerConfig()
        self.g4file = g4file if g4file else "general_fuzzers/g4_files/default.g4"
        self.executor = DefaultExecutor(targetProgram, is_script=is_script, flags=flags or [], timeout=timeout)
        self.failureOracle = failureOracle
        # Auto-detect blackbox: anything that is not a .py file is treated as a binary
        is_blackbox = not targetProgram.endswith(".py")
        if coverageTracker is not None:
            self.coverageTracker = coverageTracker
        elif is_blackbox:
            self.coverageTracker = BlackboxCoverage()
        else:
            filter_kw = os.path.splitext(os.path.basename(targetProgram))[0]
            self.coverageTracker = WhiteboxCoverage(filter_keyword="buggy_json") #Hardcoded DO change it

        # Add to Fuzzer.__init__(), after self.coverageTracker is assigned
        if isinstance(self.coverageTracker, WhiteboxCoverage):
            for stale_file in (_WHITEBOX_LOG, ".coverage_whitebox.json"):
                p = Path(stale_file)
                if p.exists():
                    p.unlink()
                    print(f"[Whitebox] Cleared stale {stale_file} for fresh session.")
            
        # Use coverage-guided oracle for blackbox targets
        if self.coverageTracker is not None:
            self.interestingOracle = make_coverage_oracle(self.coverageTracker)
        else:
            self.interestingOracle = interestingOracle

        if mutator_type == "radamsa":
            self.mutator = RadamsaMutator()
        elif mutator_type == "smart":
            self.mutator = SmartMutator(flag="all")
        else:
            self.mutator = AntlrMutator(self.g4file)

        print(f"Using mutator: {type(self.mutator).__name__}")
        self.queue = initialSeeds if initialSeeds else generate_from_grammar(self.g4file, num_samples=50) #Hardcoded value
        self.visited = set()
        self.captured_failures = set()
        self.unique_failures = []

    def _update_whitebox_from_log(self, item):
        try:
            log = json.loads(Path(_WHITEBOX_LOG).read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            print("[Whitebox] WARNING: could not read coverage_log.json")
            return

        if not log:
            return

        # Normalize exactly like DefaultExecutor.run() for script args.
        # Radamsa can emit invalid UTF-8 bytes, so strict decode crashes in whitebox mode.
        if isinstance(item, bytes):
            seed_str = item.decode(errors="replace").strip()
        else:
            seed_str = str(item).strip()

        # Find the most recent entry for this exact seed
        current = None
        for entry in reversed(log):
            if entry.get("seed") == seed_str:
                current = entry
                break

        if current is None:
            print(f"[Whitebox] WARNING: no log entry found for seed {seed_str[:40]!r}")
            return

        current_idx = current["index"]

        # Get the entry immediately before this one (by index) for delta
        previous = None
        for entry in reversed(log):
            if entry["index"] == current_idx - 1:
                previous = entry
                break

        if previous is not None:
            branch_delta = current["branch_coverage"]["hit"] - previous["branch_coverage"]["hit"]
            line_delta   = current["line_coverage"]["hit"]   - previous["line_coverage"]["hit"]
        else:
            # First entry ever — absolute hit count is the delta
            branch_delta = current["branch_coverage"]["hit"]
            line_delta   = current["line_coverage"]["hit"]

        branch_delta = max(0, branch_delta)
        line_delta   = max(0, line_delta)

        print(f"[Whitebox] index={current_idx} | branch_delta={branch_delta} | line_delta={line_delta} | seed={seed_str[:40]!r}")

        seed_key = item if isinstance(item, bytes) else item.encode()
        self.coverageTracker.seed_branch_counts[seed_key] = branch_delta
        self.coverageTracker.seed_line_counts[seed_key]   = line_delta
        self.coverageTracker.total_executions += 1
        fp = hash(current["branch_coverage"]["hit"])
        self.coverageTracker.seen_fingerprints[fp] = \
            self.coverageTracker.seen_fingerprints.get(fp, 0) + 1
    
    def extract_excmessage_line(stderr, exc_type):
        possible_failures = ["ValidityBug", "InvalidityBug", "InvalidCidrFormatError", "PerformanceBug", "FunctionalBug", "BoundaryBug", "ReliabilityBug", "JSONDecodeError", "CidrizeError"]
        stdout_lines = stderr.split("\n")
        for line in stdout_lines:
            if exc_type in line:
                return line

    def _record_failure(self, item, result, output_path="bug_inputs.csv"):
        print("[RecordFailure called]")
        bug_dict = {"validity":["ValidityBug"],
                    "invalidity":["InvalidityBug", "InvalidCidrFormatError"],
                    "performace":["PerformanceBug"],
                    "functional":["FunctionalBug"],
                    "boundary":["BoundaryBug"],
                    "reliability":["ReliabilityBug"],
                    "bonus":["JSONDecodeError", "CidrizeError"]}
        
        found = False
        for key in bug_dict.keys():
            for e in bug_dict[key]:
                if e in result.get("stdout", "") or e in result.get("stderr", ""):
                    print(f"[TEST] Failure recorded: {e}")
                    found = True
                    bug_type = key
                    exc_type = e
                    exc_message = result["stderr"]
                    stdout_lines = result["stderr"].split("\n")
                    for line in stdout_lines:
                        if exc_type in line:
                            try:
                                exc_message = line.split(":")[1]
                            except:
                                exc_message = line
                            break
            if found == True:
                break
        if found == False:
            bug_type = ""
            exc_type = ""
            try:
                exc_message = result["stderr"].split("\n")[-2]
            except:
                exc_message = result["stderr"]

        if isinstance(item, bytes):
            try:
                input_str = item.decode("utf-8")
            except UnicodeDecodeError:
                input_str = item.decode("latin-1")
        else:
            input_str = str(item)
        if (input_str, exc_type, exc_message) not in self.unique_failures:
            self.unique_failures.append((input_str, exc_type, exc_message))

            file_exists = Path(output_path).exists()
            with open(output_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=[
                    "bug_type", "exc_type", "exc_message",
                    "input", "timestamp",
                ])
                if not file_exists:
                    writer.writeheader()
                writer.writerow({
                    "bug_type":    bug_type,
                    "exc_type":    exc_type,
                    "exc_message": exc_message,
                    "input":       input_str,
                    "timestamp":   datetime.utcnow().isoformat(timespec="seconds"),
                })
        return exc_type + ":" +exc_message

    def run(self, item, bugfile="bug_inputs.csv"):
        if len(item) > self.config.max_input_size:
            print(f"Skipping item of size {len(item)} as it exceeds max input size of {self.config.max_input_size}.")
            return False
        if self.config.deduplicate and item in self.visited:
            print(f"Skipping item as it has already been visited.")
            return False
        self.visited.add(item)

        is_whitebox = isinstance(self.coverageTracker, WhiteboxCoverage)

        execution_seconds = 0.0
        generation_seconds = 0.0

        start_exec = time.time()
        result = self.executor.run(item)
        execution_seconds += time.time() - start_exec

        if self.coverageTracker is not None:
            if is_whitebox:
                # The subprocess wrote a new entry to coverage_log.json.
                # Read the delta from the last two entries: current minus previous cumulative.
                self._update_whitebox_from_log(item)
            else:
                self.coverageTracker.update(result, item)

        if self.failureOracle(result):
            print(f"Found failure with input: {item}")
            self.captured_failures.add(item)
            self._record_failure(item, result, output_path=bugfile)

        energy = assignEnergy(item, self.coverageTracker)
        print(f"\n[ENERGY] Energy for seed: {item} : {energy}.")

        for _ in range(energy):
            start_gen = time.time()
            mutated_item = self.mutator.mutate(item)
            generation_seconds += time.time() - start_gen

            start_exec = time.time()
            mutated_result = self.executor.run(mutated_item)
            execution_seconds += time.time() - start_exec

            if self.coverageTracker is not None:
                if is_whitebox:
                    self._update_whitebox_from_log(mutated_item)
                else:
                    self.coverageTracker.update(mutated_result, mutated_item)

            if self.failureOracle(mutated_result):
                print(f"Found failure with mutated input: {mutated_item}")
                fail_fingerprint = self._record_failure(mutated_item, mutated_result, output_path=bugfile)
                self.captured_failures.add(fail_fingerprint)
            if self.interestingOracle(mutated_result, mutated_item):
                if len(self.queue) < self.config.max_queue_size:
                    print(f"Found interesting input: {mutated_item}")
                    self.queue.append(mutated_item)
                else:
                    print(f"[Queue cap reached ({self.config.max_queue_size})] Discarding interesting input.")

        self.last_generation_seconds = generation_seconds
        self.last_execution_seconds = execution_seconds
        self.last_generated_count = max(1, energy)
        return False

def fuzzer_main(targetProgram, is_script=False, flags=None, timeout=2.0, g4file=None, initialSeeds=None, mutator_type="antlr", bugfile="bug_inputs.csv"):
    FuzzerInstance = Fuzzer(targetProgram, is_script=is_script, flags=flags, timeout=timeout, g4file=g4file, initialSeeds=initialSeeds, mutator_type=mutator_type)
    iterations = 0
    max_iter = FuzzerInstance.config.max_iterations
    max_time = FuzzerInstance.config.max_time_seconds
    max_queue = FuzzerInstance.config.max_queue_size
    start_time = time.time()
    logger = ExperimentLogger()
    run_ctx = logger.begin_run(
        target=targetProgram,
        is_script=is_script,
        mutator=mutator_type,
        g4file=g4file,
        flags=flags,
        config=FuzzerInstance.config,
        timeout=timeout,
    )

    print(f"[Fuzzer] Max queue size: {max_queue}. Time limit: {f'{max_time}s' if max_time else 'none'}.")

    stop_reason = "queue empty"
    while len(FuzzerInstance.queue) > 0:
        elapsed = time.time() - start_time
        if iterations >= max_iter:
            stop_reason = f"max iterations ({max_iter})"
            break
        if max_time is not None and elapsed >= max_time:
            stop_reason = f"time limit ({max_time}s)"
            break

        item = chooseNext(FuzzerInstance.queue, FuzzerInstance.coverageTracker)
        if item is None:
            break
        item = item if isinstance(item, bytes) else item.encode()
        elapsed = time.time() - start_time
        unique_b = len(FuzzerInstance.coverageTracker.seen_fingerprints) if FuzzerInstance.coverageTracker else "N/A"

        print(f"\n[{iterations+1}/{max_iter}] Elapsed: {_fmt_time(elapsed)} | Queue: {len(FuzzerInstance.queue)+1} | "
              f"Failures: {len(FuzzerInstance.captured_failures)} | Unique behaviors: {unique_b}")
        print(f"Testing seed: {item[:80]}{'...' if len(item) > 80 else ''}")

        # Snapshot branch/line delta BEFORE run() so we see what assignEnergy will use
        b_delta = "N/A"
        l_delta = "N/A"
        energy_preview = 5
        if FuzzerInstance.coverageTracker is not None:
            seed_key = item if isinstance(item, bytes) else item.encode()
            b_delta = FuzzerInstance.coverageTracker.seed_branch_counts.get(seed_key, 0)
            l_delta = FuzzerInstance.coverageTracker.seed_line_counts.get(seed_key, 0)
            energy_preview = assignEnergy(item, FuzzerInstance.coverageTracker)
            print(f"[ITER {iterations+1}] branch_delta={b_delta} | line_delta={l_delta} | energy={energy_preview}")
        failures_before = len(FuzzerInstance.captured_failures)
        FuzzerInstance.run(item, bugfile=bugfile)
        failures_after = len(FuzzerInstance.captured_failures)
        tracker = FuzzerInstance.coverageTracker
        unique_behaviors = len(getattr(tracker, "seen_fingerprints", {})) if tracker is not None else 0
        total_executions = getattr(tracker, "total_executions", 0) if tracker is not None else 0
        generation_seconds = getattr(FuzzerInstance, "last_generation_seconds", 0.0)
        execution_seconds = getattr(FuzzerInstance, "last_execution_seconds", 0.0)
        generated_count = getattr(FuzzerInstance, "last_generated_count", 1)

        logger.log_iteration(
            ctx=run_ctx,
            iteration=iterations + 1,
            elapsed_seconds=time.time() - start_time,
            seed=item,
            queue_size=len(FuzzerInstance.queue),
            failures_before=failures_before,
            failures_after=failures_after,
            unique_behaviors=unique_behaviors,
            total_executions=total_executions,
            branch_delta=b_delta,
            line_delta=l_delta,
            energy=energy_preview,
            generation_seconds=generation_seconds,
            execution_seconds=execution_seconds,
            generated_count=generated_count,
        )

        iterations += 1

    total_elapsed = time.time() - start_time
    print(f"\n[Fuzzer] Stopped: {stop_reason}")
    print(f"[Fuzzer] Total seeds processed : {iterations}")
    print(f"[Fuzzer] Total elapsed time    : {_fmt_time(total_elapsed)}")
    print(f"[Fuzzer] Captured failures     : {len(FuzzerInstance.captured_failures)}")

    tracker = FuzzerInstance.coverageTracker
    unique_behaviors = len(getattr(tracker, "seen_fingerprints", {})) if tracker is not None else 0
    total_executions = getattr(tracker, "total_executions", 0) if tracker is not None else 0

    logger.finalize_run(
        ctx=run_ctx,
        total_iterations=iterations,
        elapsed_seconds=total_elapsed,
        captured_failures=len(FuzzerInstance.captured_failures),
        unique_behaviors=unique_behaviors,
        total_executions=total_executions,
        stop_reason=stop_reason,
        avg_generation_seconds=(getattr(FuzzerInstance, "last_generation_seconds", 0.0) / max(getattr(FuzzerInstance, "last_generated_count", 1), 1)),
        avg_execution_seconds=(getattr(FuzzerInstance, "last_execution_seconds", 0.0) / max(getattr(FuzzerInstance, "last_generated_count", 1) + 1, 1)),
    )
    logger.print_energy_table(run_ctx)
    print(f"[Fuzzer] Run ID                : {run_ctx['run_id']}")
    print(f"[Fuzzer] Per-seed trace log    : {logger.per_seed_path}")
    print(f"[Fuzzer] Run summary log       : {logger.run_summary_path}")

    if FuzzerInstance.coverageTracker is not None:
        if isinstance(FuzzerInstance.coverageTracker, WhiteboxCoverage):
            FuzzerInstance.coverageTracker.report()
        else:
            FuzzerInstance.coverageTracker.print_report()
            log_path = os.path.join("general_fuzzers", "logs", "blackbox_coverage.csv")
            FuzzerInstance.coverageTracker.export_csv(log_path)

if __name__ == "__main__":
    print("=== Simple Fuzzer Launcher ===\n")

    # Target program (required)
    targetProgram = input("Enter the path to the target program: ").strip()
    if not targetProgram:
        print("Error: Target program path is required!")
        exit(1)

    # Ask if binary or script
    target_type = input("Is this a binary or a script? (b/s): ").strip().lower()
    while target_type not in ("b", "s"):
        print("Please enter 'b' for binary or 's' for script.")
        target_type = input("Is this a binary or a script? (b/s): ").strip().lower()
    is_script = target_type == "s"

    # Flags (optional list)
    flags_input = input("Enter flags (space-separated (E.g. --ipstr --verbose --debug), or press Enter for none): ").strip()
    flags = list(flags_input.split()) if flags_input else None

    # Timeout (optional, default 2.0)
    timeout_input = input("Enter timeout in seconds (default 2.0): ").strip()
    try:
        timeout = float(timeout_input) if timeout_input else 2.0
    except ValueError:
        print("Invalid timeout value. Using default 2.0 seconds.")
        timeout = 2.0

    # g4file (optional)
    g4file = input("Enter path to g4file (or press Enter for none): ").strip()
    if not g4file:
        g4file = None

    # Initial seeds (optional list)
    seeds_input = input("Enter initial seeds (space-separated, or press Enter for none): ").strip()
    initialSeeds = seeds_input.split() if seeds_input else None

    # Mutator type
    mutator_type = input("Mutator type (radamsa/antlr/smart, default=antlr): ").strip() or "antlr"

    bugfile = input("Enter filepath to save bugs (Default: bug_inputs.csv): ")
    if not bugfile:
        bugfile = "bug_inputs.csv"

    print("\nStarting fuzzer with the following settings:")
    print(f"  Target          : {targetProgram}")
    print(f"  Type            : {'Script' if is_script else 'Binary'}")
    print(f"  Flags           : {flags}")
    print(f"  Timeout         : {timeout} seconds")
    print(f"  G4 File         : {g4file}")
    print(f"  Initial Seeds   : {initialSeeds}")
    print(f"  Mutator Type    : {mutator_type}")
    print(f"  Output File    : {bugfile}")
    print("-" * 60)

    # Launch the fuzzer
    fuzzer_main(
        targetProgram=targetProgram,
        is_script=is_script,
        flags=flags,
        timeout=timeout,
        g4file=g4file,
        initialSeeds=initialSeeds,
        mutator_type=mutator_type,
        bugfile=bugfile
    )

# IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin/linux-ipv4-parser
# --ipstr
# 15
# general_fuzzers/g4_files/IPv4.g4
# 0.0.0.0 00.01.002.000 1.2.3.4 09.10.99.100 127.0.0.1 192.168.001.001 249.250.251.252 255.255.255.255

# IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin/linux-ipv6-parser
# --ipstr
# 15
# general_fuzzers/g4_files/IPv6.g4
# 2001:0db8:0000:0000:0000:ff00:0042:8329 2001:db8:0:0:0:0:192.0.2.33 2001:db8:: 2001:db8::1 2001:db8::192.0.2.33 2001:db8::1:2 2001:db8::1:192.0.2.33 2001:db8::1:2:3 2001:db8::1:2:192.0.2.33 2001:db8::1:2:3:4 2001:db8::1:2:3:192.0.2.33 2001:db8::1:2:3:4:5 2001::1:2:3:4:5:6 ::192.0.2.33


# cidrize-runner/cidrize-runner-main/bin/linux-cidrize-runner
# --func cidrize --raise-errors --ipstr
# 15
# general_fuzzers/g4_files/cidrize.g4
# 192.0.2.18 192.0.20.64/26 192.0.2.80-192.0.2.85 192.0.2.170-175 192.0.2.8[0-5] 192.0.2.[5678]

#To start  running in CLI : PYTHONPATH=$PYTHONPATH:json-decoder/json-decoder-main python -m general_fuzzers.core.fuzzer

#json-decoder/json-decoder-main/target_decoder_stv.py
#s
# --show-coverage  --str-json
#general_fuzzers/g4_files/json.g4
#{"name":"Alice","age":30} {"key":"\b"} {"key": "\u1234"}
