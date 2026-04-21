#!/usr/bin/env python3
"""Test that the logger can write to the correct path."""
import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from general_fuzzers.utils.experiment_logger import ExperimentLogger

print("Testing logger path resolution...")
logger = ExperimentLogger()

print(f"Log directory: {logger.log_dir}")
print(f"Per-seed path: {logger.per_seed_path}")
print(f"Run summary path: {logger.run_summary_path}")

# Verify directory exists
if os.path.exists(logger.log_dir):
    print(f"✓ Log directory exists: {logger.log_dir}")
else:
    print(f"✗ Log directory does NOT exist: {logger.log_dir}")
    sys.exit(1)

# Try writing a test row
print("\nTesting CSV write...")
test_ctx = logger.begin_run(
    target="test_target.py",
    is_script=True,
    mutator="smart",
    g4file="test.g4",
    flags=[],
    config=type('Config', (), {
        'max_iterations': 10,
        'max_time_seconds': None,
        'max_queue_size': 100
    })(),
    timeout=2.0
)

try:
    logger.log_iteration(
        ctx=test_ctx,
        iteration=1,
        elapsed_seconds=1.5,
        seed=b"test_seed",
        queue_size=5,
        failures_before=0,
        failures_after=0,
        unique_behaviors=1,
        total_executions=10,
        branch_delta=0,
        line_delta=0,
        energy=5,
    )
    print("✓ Successfully wrote to per_seed_trace.csv")
except Exception as e:
    print(f"✗ Failed to write: {e}")
    sys.exit(1)

# Verify the file was written
if os.path.exists(logger.per_seed_path):
    print(f"✓ CSV file exists: {logger.per_seed_path}")
    with open(logger.per_seed_path, 'r') as f:
        lines = f.readlines()
        print(f"  File has {len(lines)} lines (header + {len(lines)-1} data rows)")
else:
    print(f"✗ CSV file does NOT exist: {logger.per_seed_path}")
    sys.exit(1)

print("\n✓ All logger path tests passed!")
