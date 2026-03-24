import hashlib
from .config import FuzzerConfig
from ..grammar_declaration.default_grammar import DefaultGrammar
from ..executors.default_executor import DefaultExecutor
from ..utils.is_interesting import isInteresting
from ..utils.is_failure import isFailure
from .mutators import RadamsaMutator

from ..executors.ip_executor import IPExecutor

class Fuzzer:
    def __init__(self, targetProgram ,config = None , grammar = None, executor = None, initialSeeds=None, failureOracle=isFailure, interestingOracle=isInteresting):
        self.config = config if config else FuzzerConfig()
        self.grammar = grammar if grammar else DefaultGrammar()
        self.executor = executor(targetProgram) if executor else DefaultExecutor(targetProgram)
        self.failureOracle = failureOracle
        self.interestingOracle = interestingOracle
        self.mutator = RadamsaMutator()
        self.queue = initialSeeds if initialSeeds else [self.grammar.create()]
        self.visited = set()

    def normalise_seeds_to_bytes(self, seeds):
        normalised_seeds = []
        for seed in seeds:
            if isinstance(seed, bytes):
                normalised_seeds.append(seed)
            elif isinstance(seed, str):
                normalised_seeds.append(seed.encode())
            else:
                raise ValueError(f"Unsupported seed type: {type(seed)}. Seeds must be of type bytes or str.")
        return normalised_seeds

    def hash_item(self,item):
        return hashlib.sha256(item).hexdigest()
    
    def run(self, item):
        if len(item) > self.config.max_input_size:
            print(f"Skipping item of size {len(item)} as it exceeds max input size of {self.config.max_input_size}.")
        hashed_item = self.hash_item(item)
        if self.config.deduplicate and hashed_item in self.visited:
            print(f"Skipping item as it has already been visited.")
            return False
        self.visited.add(hashed_item)
        result = self.executor.run(item)
        if self.failureOracle(result):
            print(f"Found failure with input: {item}")
            return True
        if self.interestingOracle(result):
            print(f"Found interesting input: {item}")
            self.queue.append(item)
            return True
        return False
    
if __name__ == "__main__":

    testFuzzer = Fuzzer("./general_fuzzers/core/linux-ipv4-parser", executor = IPExecutor)

    # A mix of normal, malformed, and malicious inputs
    sanity_inputs = [
        b"192.168.1.1",          # 1. Valid IPv4
        b"256.0.0.1",            # 2. Invalid IP (Out of bounds)
        b"not_an_ip",            # 3. Completely invalid text
        b"",                     # 4. Empty input
        b"A" * 1000,             # 5. Basic buffer overflow test (1000 bytes)
        b"%s%p%n",               # 6. Format string vulnerability test
        b"127.0.0.1\x00extra",   # 7. Null byte injection
    ]

    print("--- Starting Fuzzer Sanity Checks ---")
    
    for i, test_input in enumerate(sanity_inputs):
        print(f"\n[Test {i+1}] Sending: {test_input[:50]}...") # Truncate long outputs
        
        # 1. Fire the input at the binary
        result = testFuzzer.executor.run(test_input)
        
        # 2. Print what the binary handed back
        print(f"  Exit Code: {result.get('exit_code')}")
        print(f"  Stdout:    {result.get('stdout', b'').strip()}")
        print(f"  Stderr:    {result.get('stderr', b'').strip()}")
        
        # 3. Test if the oracle correctly identifies crashes vs. graceful exits
        is_crash = testFuzzer.failureOracle(result)
        if is_crash:
            print("  -> ORACLE VERDICT: 🚨 CRASH DETECTED 🚨")
        else:
            print("  -> ORACLE VERDICT: ✅ Handled gracefully")

    print("\n--- Sanity Checks Complete ---")