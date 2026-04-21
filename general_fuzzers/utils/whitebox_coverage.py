from __future__ import annotations

import ast
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from datetime import datetime


def _branch_point_lines(path: str) -> set[int]:
    try:
        source = Path(path).read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source)
    except Exception:
        return set()

    points: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.BoolOp)):
            points.add(node.lineno)
        elif isinstance(node, ast.ExceptHandler):
            points.add(node.lineno)
        elif hasattr(ast, "TryStar") and isinstance(node, ast.TryStar):
            points.add(node.lineno)
    return points


def _count_static_branch_edges(path: str) -> int:
    try:
        source = Path(path).read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source)
    except Exception:
        return 0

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


def _count_executable_lines(path: str) -> int:
    _SKIP = (ast.Load, ast.Store, ast.Del, ast.arg,
             ast.expr_context, ast.operator, ast.boolop,
             ast.cmpop, ast.unaryop)
    try:
        source = Path(path).read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(source)
        return len({n.lineno for n in ast.walk(tree)
                    if hasattr(n, "lineno") and not isinstance(n, _SKIP)})
    except Exception:
        return 0


def _short_path(path: str) -> str:
    parts = Path(path).parts
    return str(Path(*parts[-2:])) if len(parts) >= 2 else path


class WhiteboxCoverage:
    def __init__(self, filter_keyword: str):
        if not filter_keyword:
            raise ValueError("filter_keyword must be a non-empty string.")
        self.filter_keyword = filter_keyword

        self.lines_hit: dict[str, set[int]] = defaultdict(set)
        self.branches_hit: dict[str, set[tuple[int, int]]] = defaultdict(set)
        self._branch_points: dict[str, set[int]] = {}

        self._prev_file: str | None = None
        self._prev_line: int | None = None

        self._run_lines_hit: dict[str, set[int]] = defaultdict(set)
        self._run_branches_hit: dict[str, set[tuple[int, int]]] = defaultdict(set)

        # === Added for full compatibility with blackbox code ===
        self.seen_fingerprints = {}
        self.total_executions = 0
        self.seed_branch_counts = {}   # seed_bytes -> new branches triggered by this seed
        self.seed_line_counts   = {}   # seed_bytes -> new lines triggered by this seed
    
    def _get_branch_points(self, filename: str) -> set[int]:
        if filename not in self._branch_points:
            self._branch_points[filename] = _branch_point_lines(filename)
        return self._branch_points[filename]

    def _trace_calls(self, frame, event, arg):
        if event == "call":
            filename = frame.f_code.co_filename
            if self.filter_keyword in filename:
                return self._trace_lines
        return None

    def _trace_lines(self, frame, event, arg):
        if event != "line":
            return self._trace_lines

        filename = frame.f_code.co_filename
        if self.filter_keyword not in filename:
            return self._trace_lines

        lineno = frame.f_lineno
        self.lines_hit[filename].add(lineno)
        self._run_lines_hit[filename].add(lineno)

        if (self._prev_file == filename and self._prev_line is not None
                and self._prev_line in self._get_branch_points(filename)):
            branch = (self._prev_line, lineno)
            self.branches_hit[filename].add(branch)
            self._run_branches_hit[filename].add(branch)

        self._prev_file = filename
        self._prev_line = lineno
        return self._trace_lines

    def start(self):
        self._prev_file = None
        self._prev_line = None
        self._run_lines_hit.clear()
        self._run_branches_hit.clear()
        sys.settrace(self._trace_calls)

    def update(self, result, input_bytes=None):
        self.total_executions += 1

        # Count what was new in this specific run
        new_lines = sum(len(v) for v in self._run_lines_hit.values())
        new_branches = sum(len(v) for v in self._run_branches_hit.values())

        # Store per-seed (this is what chooseNext and assignEnergy expect)
        seed_key = input_bytes if isinstance(input_bytes, bytes) else (input_bytes or b"").encode()
        self.seed_line_counts[seed_key] = new_lines
        self.seed_branch_counts[seed_key] = new_branches

        # Simple fingerprint for seen_fingerprints compatibility
        fp = hash(str(result))
        if fp not in self.seen_fingerprints:
            self.seen_fingerprints[fp] = 1
        else:
            self.seen_fingerprints[fp] += 1

    def stop(self):
        sys.settrace(None)

    def reset(self):
        self.lines_hit.clear()
        self.branches_hit.clear()
        self._branch_points.clear()
        self._run_lines_hit.clear()
        self._run_branches_hit.clear()
        self.seen_fingerprints.clear()
        self.seed_branch_counts.clear()
        self.seed_line_counts.clear()
        self.total_executions = 0
        self._prev_file = None
        self._prev_line = None

    def save(self, path: str):
        store = self._read_store(path)

        for fname, lines in self.lines_hit.items():
            store["lines"].setdefault(fname, [])
            store["lines"][fname] = sorted(set(store["lines"][fname]) | lines)

        for fname, branches in self.branches_hit.items():
            store["branches"].setdefault(fname, [])
            existing = {tuple(b) for b in store["branches"][fname]}
            store["branches"][fname] = sorted(existing | branches)

        with open(path, "w", encoding="utf-8") as fh:
            json.dump(store, fh, indent=2)

    def load(self, path: str):
        store = self._read_store(path)
        for fname, lines in store.get("lines", {}).items():
            self.lines_hit[fname] |= set(lines)
        for fname, branches in store.get("branches", {}).items():
            self.branches_hit[fname] |= {tuple(b) for b in branches}

    @staticmethod
    def _read_store(path: str) -> dict:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        return {"lines": {}, "branches": {}}

    def get_current_run_stats(self) -> dict:
        hit_l = sum(len(v) for v in self._run_lines_hit.values())
        total_l = sum(_count_executable_lines(f) for f in self._run_lines_hit)
        hit_b = sum(len(v) for v in self._run_branches_hit.values())
        total_b = sum(_count_static_branch_edges(f) for f in self._run_lines_hit)
        return {"lines_hit": hit_l, "lines_total": total_l,
                "branches_hit": hit_b, "branches_total": total_b}

    def get_cumulative_stats(self) -> dict:
        hit_l = sum(len(v) for v in self.lines_hit.values())
        total_l = sum(_count_executable_lines(f) for f in self.lines_hit)
        hit_b = sum(len(v) for v in self.branches_hit.values())
        total_b = sum(_count_static_branch_edges(f) for f in self.lines_hit)
        return {"lines_hit": hit_l, "lines_total": total_l,
                "branches_hit": hit_b, "branches_total": total_b}

    def log_seed_coverage(self, seed: str, log_file: str, index: int) -> None:
        stats = self.get_cumulative_stats()

        entry = {
            "index": index,
            "seed": seed,
            "timestamp": datetime.now().isoformat(),
            "line_coverage": {
                "hit": stats["lines_hit"],
                "total": stats["lines_total"],
                "percentage": (stats["lines_hit"] / stats["lines_total"] * 100)
                              if stats["lines_total"] else 0,
            },
            "branch_coverage": {
                "hit": stats["branches_hit"],
                "total": stats["branches_total"],
                "percentage": (stats["branches_hit"] / stats["branches_total"] * 100)
                              if stats["branches_total"] else 0,
            },
        }

        existing = []
        if os.path.exists(log_file):
            try:
                with open(log_file, "r", encoding="utf-8") as f:
                    existing = json.load(f)
            except (json.JSONDecodeError, ValueError):
                existing = []

        existing.append(entry)
        with open(log_file, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2)

    def report(self):
        sep = "=" * 60
        print(f"\n{sep}")
        print("WHITE-BOX COVERAGE REPORT  (sys.settrace)")
        print("  Cumulative coverage across all runs")
        print(sep)

        if not self.lines_hit:
            print("  No coverage data recorded yet.")
            print(sep)
            return

        total_hit_l = total_src_l = total_hit_b = total_src_b = 0

        print(f"\n  {'file':<35} {'lines':>18}  {'branches':>18}")
        print(f"  {'-'*35} {'-'*18}  {'-'*18}")

        for fname in sorted(self.lines_hit.keys()):
            hit_l = len(self.lines_hit[fname])
            hit_b = len(self.branches_hit.get(fname, set()))
            src_l = _count_executable_lines(fname)
            src_b = _count_static_branch_edges(fname)

            l_str = f"{hit_l}/{src_l} ({min(hit_l/src_l*100,100):.0f}%)" if src_l else f"{hit_l}/?"
            b_str = f"{hit_b}/{src_b} ({min(hit_b/src_b*100,100):.0f}%)" if src_b else f"{hit_b}/?"

            print(f"  {_short_path(fname):<35} {l_str:>18}  {b_str:>18}")

            total_hit_l += hit_l
            total_src_l += src_l or 0
            total_hit_b += hit_b
            total_src_b += src_b or 0

        print(f"\n  {'-'*72}")
        tl = f"{total_hit_l}/{total_src_l} ({min(total_hit_l/total_src_l*100,100):.1f}%)" if total_src_l else str(total_hit_l)
        tb = f"{total_hit_b}/{total_src_b} ({min(total_hit_b/total_src_b*100,100):.1f}%)" if total_src_b else str(total_hit_b)
        print(f"  {'TOTAL':<35} {tl:>18}  {tb:>18}")
        print(sep)
        
    def get_new_coverage_delta(self) -> dict:
        new_lines = sum(len(v) for v in self._run_lines_hit.values())
        new_branches = sum(len(v) for v in self._run_branches_hit.values())
        return {
            "new_lines": new_lines,
            "new_branches": new_branches,
        }

    def coverage_feedback(self) -> str:
        singles = self.single_sided_branches()
        if not singles:
            return "All branches at covered points have both sides executed."

        lines = ["Branch points with only ONE side executed:"]
        for fname, branches in singles.items():
            lines.append(f"\n  {_short_path(fname)}")
            for from_line, taken_to in branches:
                lines.append(f"    line {from_line}: only executed path to line {taken_to}")
                lines.append(f"      -> the OTHER path (to a different line) is NEVER taken")
        return "\n".join(lines)

    def single_sided_branches(self) -> dict[str, list[tuple[int, int]]]:
        result: dict[str, list[tuple[int, int]]] = {}
        for fname, branches in self.branches_hit.items():
            by_from: dict[int, set[int]] = defaultdict(set)
            for from_l, to_l in branches:
                by_from[from_l].add(to_l)
            singles = [(from_l, next(iter(targets)))
                       for from_l, targets in by_from.items() if len(targets) == 1]
            if singles:
                result[fname] = singles
        return result