"""
target_decoder_stv.py
─────────────────────
Simple harness for buggy_json.decoder_stv — shows only cumulative coverage.
"""

import sys
import json
from argparse import ArgumentParser
from pathlib import Path
from datetime import datetime

# Path setup
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent.parent
sys.path.insert(0, str(_ROOT))

from white_box_tracer import WhiteBoxTracer
from buggy_json import loads
from buggy_json.decoder_stv import InvalidityBug, JSONDecodeError, PerformanceBug


_FILTER_KEYWORD = "buggy_json"
_DEFAULT_COV_FILE = ".coverage_whitebox.json"
_COVERAGE_LOG_FILE = "coverage_log.json"


def build_parser():
    p = ArgumentParser(description="Simple white-box coverage harness")
    p.add_argument("--str-json", help="JSON string to decode")
    p.add_argument("--coverage-file", default=_DEFAULT_COV_FILE,
                   help=f"Coverage file (default: {_DEFAULT_COV_FILE})")
    p.add_argument("--show-coverage", action="store_true", help="Show coverage report")
    p.add_argument("--reset-coverage", action="store_true", help="Reset coverage file")
    p.add_argument("--show-feedback", action="store_true", help="Show branch feedback")
    return p


def log_coverage_entry(seed: str, tracer: WhiteBoxTracer):
    """Log coverage stats for a seed to a generic log file"""
    
    # Calculate cumulative stats
    total_hit_lines = 0
    total_src_lines = 0
    total_hit_branches = 0
    total_src_branches = 0
    
    for fname in tracer.lines_hit.keys():
        total_hit_lines += len(tracer.lines_hit[fname])
        total_src_lines += _count_executable_lines(fname) or 0
        total_hit_branches += len(tracer.branches_hit.get(fname, set()))
        total_src_branches += _count_static_branch_edges(fname) or 0
    
    # Get next index
    next_index = 0
    existing_entries = []
    if Path(_COVERAGE_LOG_FILE).exists():
        try:
            with open(_COVERAGE_LOG_FILE, 'r', encoding='utf-8') as f:
                existing_entries = json.load(f)
                next_index = len(existing_entries)
        except (json.JSONDecodeError, ValueError):
            pass
    
    # Create entry
    entry = {
        "index": next_index,
        "seed": seed,
        "timestamp": datetime.now().isoformat(),
        "line_coverage": {
            "hit": total_hit_lines,
            "total": total_src_lines,
            "percentage": (total_hit_lines / total_src_lines * 100) if total_src_lines else 0
        },
        "branch_coverage": {
            "hit": total_hit_branches,
            "total": total_src_branches,
            "percentage": (total_hit_branches / total_src_branches * 100) if total_src_branches else 0
        }
    }
    
    # Append and save
    existing_entries.append(entry)
    with open(_COVERAGE_LOG_FILE, 'w', encoding='utf-8') as f:
        json.dump(existing_entries, f, indent=2)
    
    print(f"Coverage logged (index {next_index})")


def _count_executable_lines(path: str) -> int:
    try:
        import ast
        source = Path(path).read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source)
        lines: set[int] = set()
        for node in ast.walk(tree):
            if hasattr(node, "lineno") and not isinstance(node, (ast.Load, ast.Store, ast.Del,
                    ast.arg, ast.expr_context, ast.operator, ast.boolop,
                    ast.cmpop, ast.unaryop)):
                lines.add(node.lineno)
        return len(lines)
    except Exception:
        return 0


def _count_static_branch_edges(path: str) -> int:
    try:
        import ast
        source = Path(path).read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source)
        edges = 0
        for node in ast.walk(tree):
            if isinstance(node, (ast.If, ast.For, ast.While, ast.Try, ast.With)):
                edges += 2
            elif isinstance(node, ast.ExceptHandler):
                edges += 2
            elif hasattr(ast, "TryStar") and isinstance(node, ast.TryStar):
                edges += 2
            elif isinstance(node, ast.BoolOp):
                edges += max(2, (len(node.values) - 1) * 2)
            elif isinstance(node, (ast.Compare, ast.UnaryOp)):
                edges += 2
        return edges
    except Exception:
        return 0


def _short_path(path: str) -> str:
    parts = Path(path).parts
    return str(Path(*parts[-2:])) if len(parts) >= 2 else path


def main():
    args = build_parser().parse_args()
    tracer = WhiteBoxTracer(filter_keyword=_FILTER_KEYWORD)

    if args.reset_coverage:
        if Path(args.coverage_file).exists():
            Path(args.coverage_file).unlink()
            print(f"Coverage reset: {args.coverage_file}")
        if Path(_COVERAGE_LOG_FILE).exists():
            Path(_COVERAGE_LOG_FILE).unlink()
            print(f"Coverage log reset: {_COVERAGE_LOG_FILE}")
        return

    # Load previous coverage
    if Path(args.coverage_file).exists():
        tracer.load(args.coverage_file)
        print(f"Loaded coverage from {args.coverage_file}\n")

    if not args.str_json:
        print("Error: --str-json is required (or use --reset-coverage)")
        sys.exit(1)

    # Run under tracer
    tracer.start()
    try:
        result = loads(args.str_json)
        print(f"Output: {result!r} (type: {type(result).__name__})")
    except PerformanceBug as e:
        print(f"PerformanceBug: {e}")
    except (InvalidityBug, JSONDecodeError) as e:
        print(f"InvalidityBug / JSONDecodeError: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")
    finally:
        tracer.stop()

    # Save cumulative coverage
    tracer.save(args.coverage_file)

    # Log coverage entry
    log_coverage_entry(args.str_json, tracer)

    # Show report
    tracer.report()

    if args.show_feedback:
        print("\n" + tracer.coverage_feedback())

    print(f"\nCoverage saved to: {args.coverage_file}")
    print(f"Coverage history logged to: {_COVERAGE_LOG_FILE}")


if __name__ == "__main__":
    main()