import hashlib
import os
import time
from .config import FuzzerConfig
from ..utils.blackbox_coverage import _fmt_time
from ..executors.default_executor import DefaultExecutor
from ..utils.is_interesting import isInteresting, make_coverage_oracle
from ..utils.is_failure import isFailure
from ..utils.blackbox_coverage import BlackboxCoverage
from .mutators import RadamsaMutator
from g4_generator import generate_from_grammar

class Fuzzer:
    def __init__(self, targetProgram, flags = None, timeout = 2.0, config = None, g4file = None, initialSeeds=None, failureOracle=isFailure, interestingOracle=isInteresting, coverageTracker=None):
        self.config = config if config else FuzzerConfig()
        self.g4file = g4file if g4file else "general_fuzzers/g4_files/default.g4"
        if flags or timeout != 2.0:
            self.executor = DefaultExecutor(targetProgram, flags=flags or [], timeout=timeout)
        else:
            self.executor = DefaultExecutor(targetProgram)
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
        self.mutator = RadamsaMutator()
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
        for _ in range(self.config.energy):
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

def fuzzer_main(targetProgram, flags = None, timeout = 2.0, g4file = None, initialSeeds=None):
    FuzzerInstance = Fuzzer(targetProgram, flags=flags, timeout=timeout, g4file=g4file, initialSeeds=initialSeeds)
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
        item = FuzzerInstance.queue.pop(0)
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

if __name__ == "__main__":
    print("=== Simple Fuzzer Launcher ===\n")

    # Target program (required)
    targetProgram = input("Enter the path to the target program: ").strip()
    if not targetProgram:
        print("Error: Target program path is required!")
        exit(1)

    # Flags (optional list)
    flags_input = input("Enter flags (space-separated (E.g. --ipstr --verbose --debug), or press Enter for none): ").strip()
    flags = list(flags_input.split()) if flags_input else None

    # Timeout (optional, default 2.0)
    timeout_input = input("Enter timeout in seconds (default 2.0): ").strip()
    try:
        timeout = float(timeout_input) if timeout_input else None
    except ValueError:
        print("Invalid timeout value. Using default 2.0 seconds.")


    # g4file (optional)
    g4file = input("Enter path to g4file (or press Enter for none): ").strip()
    if not g4file:
        g4file = None

    # Initial seeds (optional list)
    seeds_input = input("Enter initial seeds (space-separated, or press Enter for none): ").strip()
    if seeds_input:
        initialSeeds = seeds_input.split()          # as list of strings
    else:
        initialSeeds = None

    print("\nStarting fuzzer with the following settings:")
    print(f"  Target       : {targetProgram}")
    print(f"  Flags        : {flags}")
    print(f"  Timeout      : {timeout} seconds")
    print(f"  G4 File      : {g4file}")
    print(f"  Initial Seeds: {initialSeeds}")
    print("-" * 60)

    # Launch the fuzzer
    fuzzer_main(
        targetProgram=targetProgram,
        flags=flags,
        timeout=timeout,
        g4file=g4file,
        initialSeeds=initialSeeds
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


