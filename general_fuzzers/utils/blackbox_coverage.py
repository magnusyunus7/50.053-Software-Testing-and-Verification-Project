import re
import csv
import os
import time
from datetime import datetime


def _fmt_time(seconds):
    seconds = int(seconds)
    if seconds < 3600:
        m, s = divmod(seconds, 60)
        return f"{m}m {s:02d}s"
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h {m:02d}m {s:02d}s"


class BlackboxCoverage:
    def __init__(self, log_dir=None):
        if log_dir is None:
            base = os.path.dirname(os.path.abspath(__file__))
            log_dir = os.path.join(base, "..", "logs")
        self.log_dir = log_dir
        # Maps fingerprint -> hit count (replaces plain set; len() still works)
        self.seen_fingerprints = {}
        self._fp_to_log_idx = {}   # fingerprint -> index in behavior_log
        self.behavior_log = []
        self.seed_branch_counts = {}  # seed_bytes -> unique behaviors triggered
        self.seed_line_counts   = {}  # seed_bytes -> new lines triggered
        self.total_executions = 0
        self._start_time = time.time()

    def _normalize_output(self, output_bytes):
        if not output_bytes:
            return ""
        # Handle both bytes (STV_Grp4_Main executor) and str (STV_Grp4 executor)
        if isinstance(output_bytes, str):
            text = output_bytes
        else:
            try:
                text = output_bytes.decode("utf-8", errors="replace")
            except Exception:
                return repr(output_bytes[:50])
        # Drop the first line if it echoes the input (e.g. "Running ... with ipstr: <INPUT>")
        lines = text.splitlines()
        filtered = [l for l in lines if not re.search(r"(with ipstr|ipstr:|input:|Running)", l, re.IGNORECASE)]
        text = "\n".join(filtered) if filtered else text
        # Normalise numbers and hex values so minor variations don't create new fingerprints
        normalized = re.sub(r"0[xX][0-9a-fA-F]+", "0xN", text)
        normalized = re.sub(r"\b\d+\b", "N", normalized)
        # Normalise any non-ASCII bytes/characters to a placeholder
        normalized = re.sub(r"[^\x00-\x7F]+", "<NON-ASCII>", normalized)
        normalized = " ".join(normalized.split())
        return normalized[:300]

    def _describe_result(self, result):
        exit_code = result.get("exit_code", "?")
        timeout = result.get("timeout", False)
        # Handle both bytes and str for stdout/stderr
        raw_stdout = result.get("stdout", b"") or b""
        raw_stderr = result.get("stderr", b"") or b""
        stdout = raw_stdout.decode("utf-8", errors="replace").strip() if isinstance(raw_stdout, bytes) else raw_stdout.strip()
        stderr = raw_stderr.decode("utf-8", errors="replace").strip() if isinstance(raw_stderr, bytes) else raw_stderr.strip()

        if timeout:
            return "TIMEOUT"
        if isinstance(exit_code, int) and exit_code < 0:
            return f"CRASH (signal {-exit_code})"
        output = stderr if stderr else stdout
        if output:
            return f"exit={exit_code} | {output[:100]}"
        return f"exit={exit_code} | (no output)"

    def compute_fingerprint(self, result):
        exit_code = result.get("exit_code", 0)
        timeout = result.get("timeout", False)
        stdout_norm = self._normalize_output(result.get("stdout", b"") or b"")
        stderr_norm = self._normalize_output(result.get("stderr", b"") or b"")
        return hash((exit_code, timeout, stdout_norm, stderr_norm))

    @staticmethod
    def _format_seed_preview(seed, max_len=80):
        if seed is None:
            return "(none)"
        preview = seed if isinstance(seed, bytes) else str(seed).encode(errors="replace")
        return f"{preview[:max_len]}{'...' if len(preview) > max_len else ''}"

    def _print_live_test_snapshot(self, input_bytes, is_new_behavior):
        stats = self.get_stats()
        width = 60
        latest = self.behavior_log[-1] if self.behavior_log else None

        print("\n" + "=" * width)
        print("        BLACKBOX COVERAGE (LIVE TEST)")
        print("=" * width)
        print(f"  Test #             : {stats['total_executions']}")
        print(f"  Seed               : {self._format_seed_preview(input_bytes)}")
        print(f"  New Behavior       : {'yes' if is_new_behavior else 'no'}")
        print(f"  Unique Behaviors   : {stats['unique_behaviors']}")
        print(f"  Elapsed Time       : {_fmt_time(stats['elapsed_seconds'])}")
        print(f"  Throughput         : {stats['executions_per_second']} exec/s")

        if latest:
            print("\n  Latest Behavior:")
            print(
                f"    [{latest['fingerprint_id']:3d}] "
                f"hits={latest['hit_count']:<5d} "
                f"{latest['timestamp']}  "
                f"{latest['description']}"
            )
        else:
            print("\n  Latest Behavior:")
            print("    (none yet)")
        print("=" * width)

    def update(self, result, input_bytes=None):
        self.total_executions += 1
        fp = self.compute_fingerprint(result)
        seed_key = input_bytes if isinstance(input_bytes, bytes) else (input_bytes or b"").encode()

        if fp not in self.seen_fingerprints:
            # New behavior — record it
            self.seen_fingerprints[fp] = 1
            if seed_key:
                self.seed_branch_counts[seed_key] = self.seed_branch_counts.get(seed_key, 0) + 1

            input_str = ""
            if input_bytes is not None:
                if isinstance(input_bytes, bytes):
                    input_str = input_bytes.decode("utf-8", errors="replace")
                else:
                    input_str = str(input_bytes)
                input_str = input_str[:200]

            entry = {
                "fingerprint_id": len(self.behavior_log) + 1,
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "description": self._describe_result(result),
                "input": input_str,
                "hit_count": 1,
            }
            self._fp_to_log_idx[fp] = len(self.behavior_log)
            self.behavior_log.append(entry)
            self._print_live_test_snapshot(input_bytes, is_new_behavior=True)
            return True

        else:
            # Seen before — increment hit count
            self.seen_fingerprints[fp] += 1
            idx = self._fp_to_log_idx[fp]
            self.behavior_log[idx]["hit_count"] = self.seen_fingerprints[fp]
            self._print_live_test_snapshot(input_bytes, is_new_behavior=False)
            return False

    def get_stats(self):
        elapsed = time.time() - self._start_time
        execs = self.total_executions
        return {
            "total_executions": execs,
            "unique_behaviors": len(self.seen_fingerprints),
            "elapsed_seconds": round(elapsed, 2),
            "executions_per_second": round(execs / max(elapsed, 0.001), 1),
        }

    def print_report(self):
        stats = self.get_stats()
        width = 60
        print("\n" + "=" * width)
        print("         BLACKBOX COVERAGE REPORT")
        print("=" * width)
        print(f"  Total Executions   : {stats['total_executions']}")
        print(f"  Unique Behaviors   : {stats['unique_behaviors']}")
        print(f"  Elapsed Time       : {_fmt_time(stats['elapsed_seconds'])}")
        print(f"  Throughput         : {stats['executions_per_second']} exec/s")
        print()
        if self.behavior_log:
            print("  Unique Behaviors Discovered (with hit counts):")
            for entry in self.behavior_log:
                print(
                    f"    [{entry['fingerprint_id']:3d}] "
                    f"hits={entry['hit_count']:<5d} "
                    f"{entry['timestamp']}  "
                    f"{entry['description']}"
                )
        else:
            print("  No behaviors recorded yet.")
        print("=" * width + "\n")

    def export_csv(self, path=None):
        if path is None:
            path = os.path.join(self.log_dir, "blackbox_coverage.csv")

        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)

        fieldnames = ["fingerprint_id", "timestamp", "hit_count", "description", "input"]

        def _safe_csv_value(value):
            # Guard CSV writer from control chars produced by fuzzed outputs.
            if value is None:
                return ""
            text = str(value)
            return text.replace("\x00", "<NUL>")

        safe_rows = []
        for entry in self.behavior_log:
            safe_rows.append({k: _safe_csv_value(entry.get(k, "")) for k in fieldnames})

        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=fieldnames,
                quoting=csv.QUOTE_ALL,
                escapechar="\\",
            )
            writer.writeheader()
            writer.writerows(safe_rows)

        print(f"[Coverage] Behavior log written to: {path}")
