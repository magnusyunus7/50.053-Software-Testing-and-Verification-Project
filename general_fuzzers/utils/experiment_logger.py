import csv
import os
import uuid
from datetime import datetime


class ExperimentLogger:
    """Simple run logger for RQ1-RQ4 (per-seed trace + per-run summary)."""

    def __init__(self, log_dir=None):
        if log_dir is None:
            # Resolve relative to the project root, not current working directory
            module_dir = os.path.dirname(os.path.abspath(__file__))  # utils/
            project_root = os.path.dirname(os.path.dirname(module_dir))  # STV_Grp4/
            self.log_dir = os.path.join(project_root, "general_fuzzers", "logs")
        else:
            self.log_dir = log_dir
        
        # Ensure log directory exists
        os.makedirs(self.log_dir, exist_ok=True)
        
        self.per_seed_path = os.path.join(self.log_dir, "per_seed_trace.csv")
        self.run_summary_path = os.path.join(self.log_dir, "run_summary.csv")

        self.per_seed_fields = [
            "run_id", "timestamp", "target", "mutator", "iteration",
            "elapsed_seconds", "seed_preview", "queue_size", "captured_failures",
            "new_failures", "unique_behaviors", "total_executions",
            "branch_delta", "line_delta", "energy",
            "generation_seconds", "execution_seconds",
            "avg_generation_seconds", "avg_execution_seconds",
        ]
        self.summary_fields = [
            "run_id", "start_time", "end_time", "target", "is_script", "mutator",
            "g4file", "flags", "max_iterations", "max_time_seconds", "max_queue_size",
            "timeout_seconds", "total_iterations", "elapsed_seconds", "captured_failures",
            "unique_behaviors", "total_executions", "time_to_first_failure_seconds",
            "stop_reason", "throughput_exec_per_sec",
            "avg_generation_seconds", "avg_execution_seconds",
        ]

    def begin_run(self, target, is_script, mutator, g4file, flags, config, timeout):
        return {
            "run_id": str(uuid.uuid4()),
            "start_time": datetime.now().isoformat(timespec="seconds"),
            "target": target,
            "is_script": is_script,
            "mutator": mutator,
            "g4file": g4file,
            "flags": " ".join(flags or []),
            "max_iterations": config.max_iterations,
            "max_time_seconds": config.max_time_seconds,
            "max_queue_size": config.max_queue_size,
            "timeout_seconds": timeout,
            "time_to_first_failure_seconds": None,
            "energy_rows": [],
        }

    def log_iteration(
        self,
        ctx,
        iteration,
        elapsed_seconds,
        seed,
        queue_size,
        failures_before,
        failures_after,
        unique_behaviors,
        total_executions,
        branch_delta,
        line_delta,
        energy,
        generation_seconds=0.0,
        execution_seconds=0.0,
        generated_count=1,
    ):
        new_failures = max(0, failures_after - failures_before)
        if ctx["time_to_first_failure_seconds"] is None and failures_after > 0:
            ctx["time_to_first_failure_seconds"] = round(elapsed_seconds, 3)

        avg_generation_seconds = generation_seconds / max(generated_count, 1)
        avg_execution_seconds = execution_seconds / max(generated_count + 1, 1)

        self._append_csv_row(
            self.per_seed_path,
            self.per_seed_fields,
            {
                "run_id": ctx["run_id"],
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "target": ctx["target"],
                "mutator": ctx["mutator"],
                "iteration": iteration,
                "elapsed_seconds": round(elapsed_seconds, 3),
                "seed_preview": self._seed_preview(seed),
                "queue_size": queue_size,
                "captured_failures": failures_after,
                "new_failures": new_failures,
                "unique_behaviors": unique_behaviors,
                "total_executions": total_executions,
                "branch_delta": branch_delta,
                "line_delta": line_delta,
                "energy": energy,
                "generation_seconds": round(generation_seconds, 6),
                "execution_seconds": round(execution_seconds, 6),
                "avg_generation_seconds": round(avg_generation_seconds, 6),
                "avg_execution_seconds": round(avg_execution_seconds, 6),
            },
        )

        ctx["energy_rows"].append(
            {
                "iteration": iteration,
                "energy": energy,
                "branch_delta": branch_delta,
                "line_delta": line_delta,
                "seed": self._seed_preview(seed, 80),
            }
        )

    def finalize_run(
        self,
        ctx,
        total_iterations,
        elapsed_seconds,
        captured_failures,
        unique_behaviors,
        total_executions,
        stop_reason,
        avg_generation_seconds=0.0,
        avg_execution_seconds=0.0,
    ):
        throughput = round(total_executions / max(elapsed_seconds, 0.001), 3)
        self._append_csv_row(
            self.run_summary_path,
            self.summary_fields,
            {
                "run_id": ctx["run_id"],
                "start_time": ctx["start_time"],
                "end_time": datetime.now().isoformat(timespec="seconds"),
                "target": ctx["target"],
                "is_script": ctx["is_script"],
                "mutator": ctx["mutator"],
                "g4file": ctx["g4file"],
                "flags": ctx["flags"],
                "max_iterations": ctx["max_iterations"],
                "max_time_seconds": ctx["max_time_seconds"],
                "max_queue_size": ctx["max_queue_size"],
                "timeout_seconds": ctx["timeout_seconds"],
                "total_iterations": total_iterations,
                "elapsed_seconds": round(elapsed_seconds, 3),
                "captured_failures": captured_failures,
                "unique_behaviors": unique_behaviors,
                "total_executions": total_executions,
                "time_to_first_failure_seconds": ctx["time_to_first_failure_seconds"],
                "stop_reason": stop_reason,
                "throughput_exec_per_sec": throughput,
                "avg_generation_seconds": round(avg_generation_seconds, 6),
                "avg_execution_seconds": round(avg_execution_seconds, 6),
            },
        )

    @staticmethod
    def print_energy_table(ctx):
        rows = ctx.get("energy_rows", [])
        print("\n" + "=" * 75)
        print(f"  ENERGY LOG - all {len(rows)} iterations")
        print("=" * 75)
        print(f"  {'Iter':>4}  {'Energy':>6}  {'BranchD':>8}  {'LineD':>6}  Seed")
        print(f"  {'-'*4}  {'-'*6}  {'-'*8}  {'-'*6}  {'-'*40}")
        for entry in rows:
            print(
                f"  {entry['iteration']:>4}  {entry['energy']:>6}  {entry['branch_delta']:>8}  "
                f"{entry['line_delta']:>6}  {entry['seed']}"
            )
        print("=" * 75)

    @staticmethod
    def _seed_preview(seed, max_len=120):
        if seed is None:
            return ""
        if isinstance(seed, bytes):
            seed = seed.decode("utf-8", errors="replace")
        return str(seed)[:max_len]

    @staticmethod
    def _append_csv_row(path, fieldnames, row):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        file_exists = os.path.exists(path)
        with open(path, "a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            if not file_exists:
                writer.writeheader()
            writer.writerow(row)
