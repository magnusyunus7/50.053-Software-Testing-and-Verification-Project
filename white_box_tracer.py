"""
white_box_tracer.py
───────────────────
Simple white-box coverage tracer using sys.settrace.
"""

from __future__ import annotations

import ast
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Set, Tuple, List, Any


# ── AST analysis ─────────────────────────────────────────────────────────────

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
    """Generous branch counting to keep percentages ≤ 100% in decoder/scanner files."""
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
        elif isinstance(node, ast.BoolOp):           # and/or chains
            edges += max(2, (len(node.values) - 1) * 2)
        elif isinstance(node, (ast.Compare, ast.UnaryOp)):
            edges += 2
    return edges


def _count_executable_lines(path: str) -> int:
    try:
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


def _short_path(path: str) -> str:
    parts = Path(path).parts
    return str(Path(*parts[-2:])) if len(parts) >= 2 else path


# ══════════════════════════════════════════════════════════════════════════════

class WhiteBoxTracer:
    def __init__(self, filter_keyword: str):
        if not filter_keyword:
            raise ValueError("filter_keyword must be a non-empty string.")
        self.filter_keyword = filter_keyword

        self.lines_hit: dict[str, set[int]] = defaultdict(set)
        self.branches_hit: dict[str, set[tuple[int, int]]] = defaultdict(set)
        self._branch_points: dict[str, set[int]] = {}

        self._prev_file: str | None = None
        self._prev_line: int | None = None
        
        # For tracking per-seed coverage
        self._run_lines_hit: dict[str, set[int]] = defaultdict(set)
        self._run_branches_hit: dict[str, set[tuple[int, int]]] = defaultdict(set)

    def _get_branch_points(self, filename: str) -> set[int]:
        if filename not in self._branch_points:
            self._branch_points[filename] = _branch_point_lines(filename)
        return self._branch_points[filename]

    # ── tracing ───────────────────────────────────────────────────────────────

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

    def stop(self):
        sys.settrace(None)

    def reset(self):
        self.lines_hit.clear()
        self.branches_hit.clear()
        self._branch_points.clear()
        self._run_lines_hit.clear()
        self._run_branches_hit.clear()
        self._prev_file = None
        self._prev_line = None

    # ── persistence ───────────────────────────────────────────────────────────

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

    # ── coverage statistics for current run ───────────────────────────────────

    def get_current_run_stats(self) -> dict:
        """Get coverage stats for the most recent run only"""
        total_hit_lines = 0
        total_src_lines = 0
        total_hit_branches = 0
        total_src_branches = 0
        
        for fname in self._run_lines_hit.keys():
            total_hit_lines += len(self._run_lines_hit[fname])
            total_src_lines += _count_executable_lines(fname) or 0
            total_hit_branches += len(self._run_branches_hit.get(fname, set()))
            total_src_branches += _count_static_branch_edges(fname) or 0
        
        return {
            'lines_hit': total_hit_lines,
            'lines_total': total_src_lines,
            'branches_hit': total_hit_branches,
            'branches_total': total_src_branches
        }
    
    def get_cumulative_stats(self) -> dict:
        """Get cumulative coverage stats across all runs"""
        total_hit_lines = 0
        total_src_lines = 0
        total_hit_branches = 0
        total_src_branches = 0
        
        for fname in self.lines_hit.keys():
            total_hit_lines += len(self.lines_hit[fname])
            total_src_lines += _count_executable_lines(fname) or 0
            total_hit_branches += len(self.branches_hit.get(fname, set()))
            total_src_branches += _count_static_branch_edges(fname) or 0
        
        return {
            'lines_hit': total_hit_lines,
            'lines_total': total_src_lines,
            'branches_hit': total_hit_branches,
            'branches_total': total_src_branches
        }
    
    def log_seed_coverage(self, seed: str, log_file: str, index: int) -> None:
        """
        Log coverage for a seed to a file in the specified format.
        Each entry is a dict containing seed, line coverage, branch coverage
        with the key being an increasing int index.
        """
        stats = self.get_cumulative_stats()
        
        entry = {
            "index": index,
            "seed": seed,
            "timestamp": datetime.now().isoformat(),
            "line_coverage": {
                "hit": stats['lines_hit'],
                "total": stats['lines_total'],
                "percentage": (stats['lines_hit'] / stats['lines_total'] * 100) if stats['lines_total'] else 0
            },
            "branch_coverage": {
                "hit": stats['branches_hit'],
                "total": stats['branches_total'],
                "percentage": (stats['branches_hit'] / stats['branches_total'] * 100) if stats['branches_total'] else 0
            }
        }
        
        # Read existing log or create new
        existing_entries = []
        if os.path.exists(log_file):
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    existing_entries = json.load(f)
            except (json.JSONDecodeError, ValueError):
                existing_entries = []
        
        # Append new entry
        existing_entries.append(entry)
        
        # Write back to file
        with open(log_file, 'w', encoding='utf-8') as f:
            json.dump(existing_entries, f, indent=2)

    # ── reporting ─────────────────────────────────────────────────────────────

    def report(self, verbose: bool = False):
        """Print cumulative coverage report only."""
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

            l_str = f"{hit_l}/{src_l} ({min(hit_l / src_l * 100, 100):.0f}%)" if src_l else f"{hit_l}/?"
            b_str = f"{hit_b}/{src_b} ({min(hit_b / src_b * 100, 100):.0f}%)" if src_b else f"{hit_b}/?"

            print(f"  {_short_path(fname):<35} {l_str:>18}  {b_str:>18}")

            total_hit_l += hit_l
            total_src_l += src_l or 0
            total_hit_b += hit_b
            total_src_b += src_b or 0

        print(f"\n  {'-'*72}")
        tl = f"{total_hit_l}/{total_src_l} ({min(total_hit_l / total_src_l * 100, 100):.1f}%)" if total_src_l else str(total_hit_l)
        tb = f"{total_hit_b}/{total_src_b} ({min(total_hit_b / total_src_b * 100, 100):.1f}%)" if total_src_b else str(total_hit_b)

        print(f"  {'TOTAL':<35} {tl:>18}  {tb:>18}")
        print(sep)

    # ── feedback (optional) ───────────────────────────────────────────────────

    def coverage_feedback(self) -> str:
        """Show which branch edges are missing."""
        
        # Collect all hit branches
        hit_branches = set()
        for fname, branches in self.branches_hit.items():
            for from_line, to_line in branches:
                hit_branches.add((from_line, to_line))
        
        # If you have a static list of ALL possible branches, compare
        # For now, show what's missing by looking at single-sided branches
        singles = self.single_sided_branches()
        
        if not singles:
            return "All branches at covered points have both sides executed."
        
        lines = ["Branch points with only ONE side executed:"]
        for fname, branches in singles.items():
            lines.append(f"\n  {_short_path(fname)}")
            for from_line, taken_to in branches:
                # The missing side is the opposite of taken_to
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