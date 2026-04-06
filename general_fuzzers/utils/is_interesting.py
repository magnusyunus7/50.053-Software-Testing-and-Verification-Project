import random


def make_coverage_oracle(coverage_tracker):
    def isInteresting(result, input_bytes=None):
        return coverage_tracker.update(result, input_bytes)
    return isInteresting


def isInteresting(result, input_bytes=None):
    return random.random() < 0.05
