import os
import sys
import subprocess
from .config import FuzzerConfig
from ..executors.default_executor import DefaultExecutor
from ..utils.is_interesting import isInteresting, get_coverage_summary
from ..utils.is_failure import isFailure
from .mutators import RadamsaMutator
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
    def __init__(self, targetProgram, is_script=False, flags = None, timeout = 2.0, config = None, g4file = None, initialSeeds=None, failureOracle=isFailure, interestingOracle=isInteresting):
        self.config = config if config else FuzzerConfig()
        self.g4file = g4file if g4file else "general_fuzzers/g4_files/default.g4"
        self.executor = DefaultExecutor(targetProgram, is_script=is_script, flags=flags or [], timeout=timeout)
        self.failureOracle = failureOracle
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
        if self.failureOracle(result):
            print(f"Found failure with input: {item}")
            self.captured_failures.add(item)
        for _ in range(self.config.energy):
            mutated_item = self.mutator.mutate(item)
            mutated_result = self.executor.run(mutated_item)
            if self.interestingOracle(mutated_result):
                print(f"Found interesting input: {mutated_item}")
                self.queue.append(mutated_item)
        return False

def fuzzer_main(targetProgram, is_script=False, coverage_target=None, flags=None, timeout=2.0, g4file=None, initialSeeds=None):
    FuzzerInstance = Fuzzer(targetProgram, is_script=is_script, flags=flags, timeout=timeout, g4file=g4file, initialSeeds=initialSeeds)
    while len(FuzzerInstance.queue) > 0:
        item = FuzzerInstance.queue.pop(0)
        item = item if isinstance(item, bytes) else item.encode()
        print(f"Testing  seed: {item}")
        FuzzerInstance.run(item)

    print(f"Captured failures: {FuzzerInstance.captured_failures}")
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
    if not is_script:
        flags_input = input("Enter flags (space-separated (E.g. --ipstr --verbose --debug), or press Enter for none): ").strip()
        flags = list(flags_input.split()) if flags_input else None
    else:
        flags = None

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

    print("\nStarting fuzzer with the following settings:")
    print(f"  Target          : {targetProgram}")
    print(f"  Type            : {'Script' if is_script else 'Binary'}")
    print(f"  Coverage Target : {coverage_target}")
    print(f"  Flags           : {flags}")
    print(f"  Timeout         : {timeout} seconds")
    print(f"  G4 File         : {g4file}")
    print(f"  Initial Seeds   : {initialSeeds}")
    print("-" * 60)

    # Launch the fuzzer
    fuzzer_main(
        targetProgram=targetProgram,
        is_script=is_script,
        coverage_target=coverage_target,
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

#To start  running in CLI : PYTHONPATH=$PYTHONPATH:json-decoder/json-decoder-main python -m general_fuzzers.core.fuzzer

#target_decoder.py
#s
#json-decoder/json-decoder-main/buggy_json/decoder_stv.py
#{"name":"Alice","age":30} {"key":"\b"} "\u123"