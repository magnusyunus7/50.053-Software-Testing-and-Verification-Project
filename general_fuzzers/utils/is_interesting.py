import ast
import random

seen_lines = set()
total_lines_in_file = None


def make_coverage_oracle(coverage_tracker):
    """Factory: returns an isInteresting oracle backed by a BlackboxCoverage tracker."""
    def isInteresting(result, input_bytes=None):
        return coverage_tracker.update(result, input_bytes)
    return isInteresting


def isInteresting(result, input_bytes=None):
    stderr = result.get("stderr", "")
    if isinstance(stderr, bytes):
        stderr = stderr.decode(errors="replace")
    for line in stderr.splitlines():
        if line.startswith("COVERED_LINES:"):
            new_lines = set(ast.literal_eval(line.split(":", 1)[1]))
            if not new_lines.issubset(seen_lines):
                seen_lines.update(new_lines)
                return True
    return False


