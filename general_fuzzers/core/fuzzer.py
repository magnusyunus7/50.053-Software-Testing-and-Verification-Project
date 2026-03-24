import hashlib
from .config import FuzzerConfig
from ..executors.default_executor import DefaultExecutor
from ..utils.is_interesting import isInteresting
from ..utils.is_failure import isFailure
from .mutators import RadamsaMutator
from g4_generator import generate_from_grammar

class Fuzzer:
    def __init__(self, targetProgram, flags = None, timeout = 2.0, config = None, g4file = None, initialSeeds=None, failureOracle=isFailure, interestingOracle=isInteresting):
        self.config = config if config else FuzzerConfig()
        self.g4file = g4file if g4file else "general_fuzzers/g4_files/default.g4"
        if flags or timeout != 2.0:
            self.executor = DefaultExecutor(targetProgram, flags=flags or [], timeout=timeout)
        else:
            self.executor = DefaultExecutor(targetProgram)
        self.failureOracle = failureOracle
        self.interestingOracle = interestingOracle
        self.mutator = RadamsaMutator()
        self.queue = initialSeeds if initialSeeds else generate_from_grammar(self.g4file, num_samples=10)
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

    testFuzzer = Fuzzer("IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin/linux-ipv4-parser", flags = ["--ipstr"], timeout=15, g4file="general_fuzzers/g4_files/IPv4.g4")

    for _ in range(testFuzzer.queue.__len__()):
        item = testFuzzer.queue.pop(0)
        item = item if isinstance(item, bytes) else item.encode()
        print(f"Testing  seed: {item}")
        testFuzzer.run(item)