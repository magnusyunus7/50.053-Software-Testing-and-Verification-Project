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
    # Handle bytes stderr (returned by the new executor) transparently
    if isinstance(stderr, bytes):
        stderr = stderr.decode(errors="replace")
    for line in stderr.splitlines():
        if line.startswith("COVERED_LINES:"):
            new_lines = set(ast.literal_eval(line.split(":", 1)[1]))
            if not new_lines.issubset(seen_lines):
                seen_lines.update(new_lines)
                return True
    return False

def get_coverage_summary(target_file):
    try:
        # Count total executable lines in the file
        with open(target_file, "r") as f:
            lines = f.readlines()
        
        total_lines = len([l for l in lines if l.strip() and not l.strip().startswith("#")])
        covered = len(seen_lines)
        not_covered = sorted([i+1 for i in range(len(lines)) 
                              if (i+1) not in seen_lines 
                              and lines[i].strip() 
                              and not lines[i].strip().startswith("#")])
        
        percentage = (covered / total_lines * 100) if total_lines > 0 else 0

        print("\n" + "=" * 60)
        print("COVERAGE SUMMARY")
        print("=" * 60)
        print(f"  Lines Covered     : {covered}")
        print(f"  Total Lines       : {total_lines}")
        print(f"  Coverage          : {percentage:.2f}%")
        print(f"  Lines NOT covered : {not_covered}")
        print("=" * 60)

    except Exception as e:
        print(f"Could not generate coverage summary: {e}")