import os
import sys
import time
from .config import FuzzerConfig
from ..executors.default_executor import DefaultExecutor
from ..utils.is_interesting import isInteresting, get_coverage_summary, make_coverage_oracle
from ..utils.is_failure import isFailure
from ..utils.choose_next import chooseNext
from ..utils.assign_energy import assignEnergy
from ..utils.blackbox_coverage import BlackboxCoverage, _fmt_time
from .mutators import RadamsaMutator, AntlrMutator, SmartMutator
from g4_generator import generate_from_grammar

SCRIPT_INTERPRETERS = {
    ".py":  [sys.executable],
    ".sh":  ["bash"],
    ".rb":  ["ruby"],
    ".js":  ["node"],
    ".pl":  ["perl"],
    ".php": ["php"],
}

class Fuzzer:
    def __init__(self, targetProgram, is_script=False, flags = None, timeout = 2.0, config = None, g4file = None, initialSeeds=None, failureOracle=isFailure, interestingOracle=isInteresting, coverageTracker=None, mutator_type="antlr"):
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
            self.coverageTracker = None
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
        self.queue = initialSeeds if initialSeeds else generate_from_grammar(self.g4file, num_samples=10)
        self.visited = set()
        self.captured_failures = set()

    # def normalise_seeds_to_bytes(self, seeds):
    #     normalised_seeds = []
    #     for seed in seeds:
    #         if isinstance(seed, bytes):
    #             normalised_seeds.append(seed)
    #         elif isinstance(seed, str):
    #             normalised_seeds.append(seed.encode())
    #         else:
    #             raise ValueError(f"Unsupported seed type: {type(seed)}. Seeds must be of type bytes or str.")
    #     return normalised_seeds

    # def hash_item(self,item):
    #     return hashlib.sha256(item).hexdigest()
    
    def run(self, item):
        if len(item) > self.config.max_input_size: # Might cause buffer overflow error to not be captured.
            print(f"Skipping item of size {len(item)} as it exceeds max input size of {self.config.max_input_size}.")
            return False
        if self.config.deduplicate and item in self.visited:
            print(f"Skipping item as it has already been visited.")
            return False
        self.visited.add(item)
        result = self.executor.run(item)
        # Record original execution in coverage tracker (blackbox targets only)
        if self.coverageTracker is not None:
            self.coverageTracker.update(result, item)
        if self.failureOracle(result):
            print(f"Found failure with input: {item}")
            self.captured_failures.add(item)
        energy = assignEnergy(item, self.coverageTracker)
        for _ in range(energy):
            mutated_item = self.mutator.mutate(item)
            # Execute the mutation first so the oracle receives the actual result
            mutated_result = self.executor.run(mutated_item)
            if self.failureOracle(mutated_result):
                print(f"Found failure with mutated input: {mutated_item}")
                self.captured_failures.add(mutated_item)
            if self.interestingOracle(mutated_result, mutated_item):
                if len(self.queue) < self.config.max_queue_size:
                    print(f"Found interesting input: {mutated_item}")
                    self.queue.append(mutated_item)
                else:
                    print(f"[Queue cap reached ({self.config.max_queue_size})] Discarding interesting input.")
        return False

def fuzzer_main(targetProgram, is_script=False, coverage_target=None, flags=None, timeout=2.0, g4file=None, initialSeeds=None, mutator_type="antlr"):
    FuzzerInstance = Fuzzer(targetProgram, is_script=is_script, flags=flags, timeout=timeout, g4file=g4file, initialSeeds=initialSeeds, mutator_type=mutator_type)
    iterations = 0
    max_iter = FuzzerInstance.config.max_iterations
    max_time = FuzzerInstance.config.max_time_seconds
    max_queue = FuzzerInstance.config.max_queue_size
    start_time = time.time()

    print(f"\n[Fuzzer] Starting. Max iterations: {max_iter}. Energy per seed: {FuzzerInstance.config.energy}.")
    print(f"[Fuzzer] Max queue size: {max_queue}. Time limit: {f'{max_time}s' if max_time else 'none'}.")
    print(f"[Fuzzer] Each iteration = 1 seed + {FuzzerInstance.config.energy} mutations = {1 + FuzzerInstance.config.energy} subprocess calls.\n")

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
        FuzzerInstance.run(item)
        iterations += 1

    total_elapsed = time.time() - start_time
    print(f"\n[Fuzzer] Stopped: {stop_reason}")
    print(f"[Fuzzer] Total seeds processed : {iterations}")
    print(f"[Fuzzer] Total elapsed time    : {_fmt_time(total_elapsed)}")
    print(f"[Fuzzer] Captured failures     : {len(FuzzerInstance.captured_failures)}")
    if FuzzerInstance.coverageTracker is not None:
        FuzzerInstance.coverageTracker.print_report()
        log_path = os.path.join("general_fuzzers", "logs", "blackbox_coverage.csv")
        FuzzerInstance.coverageTracker.export_csv(log_path)
    get_coverage_summary(coverage_target)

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

    # Ask for coverage target file (optional)
    coverage_target = input("Enter path to file to measure coverage on (or press Enter to skip): ").strip()
    if not coverage_target:
        coverage_target = None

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

    print("\nStarting fuzzer with the following settings:")
    print(f"  Target          : {targetProgram}")
    print(f"  Type            : {'Script' if is_script else 'Binary'}")
    print(f"  Coverage Target : {coverage_target}")
    print(f"  Flags           : {flags}")
    print(f"  Timeout         : {timeout} seconds")
    print(f"  G4 File         : {g4file}")
    print(f"  Initial Seeds   : {initialSeeds}")
    print(f"  Mutator Type    : {mutator_type}")
    print("-" * 60)

    # Launch the fuzzer
    fuzzer_main(
        targetProgram=targetProgram,
        is_script=is_script,
        coverage_target=coverage_target,
        flags=flags,
        timeout=timeout,
        g4file=g4file,
        initialSeeds=initialSeeds,
        mutator_type=mutator_type
    )

# IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin/linux-ipv4-parser
# --ipstr
# 15
# general_fuzzers/g4_files/IPv4.g4

# IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin/linux-ipv6-parser
# --ipstr
# 15
# general_fuzzers/g4_files/IPv6.g4

# cidrize-runner/cidrize-runner-main/bin/linux-cidrize-runner
# --func cidrize --ipstr
# 15
# general_fuzzers/g4_files/cidrize.g4

#To start  running in CLI : PYTHONPATH=$PYTHONPATH:json-decoder/json-decoder-main python -m general_fuzzers.core.fuzzer

#json-decoder/json-decoder-main/json_decoder_stv.py
#s
# --show-coverage  --str-json
#general_fuzzers/g4_files/json.g4
#{"name":"Alice","age":30} {"key":"\b"} "\u123"
