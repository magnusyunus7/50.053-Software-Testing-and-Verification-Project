import pandas as pd
import matplotlib.pyplot as plt
import os

# Load the CSV files
per_seed = pd.read_csv("general_fuzzers/logs/per_seed_trace.csv")
run_summary = pd.read_csv("general_fuzzers/logs/run_summary.csv")

# Create output directory for plots
os.makedirs("general_fuzzers/logs/plots", exist_ok=True)

# ===== RQ1: Effectiveness (Coverage Growth) =====
fig, axes = plt.subplots(1, 2, figsize=(14, 5))

for run_id in per_seed['run_id'].unique():
    run_data = per_seed[per_seed['run_id'] == run_id].sort_values('iteration')
    axes[0].plot(run_data['iteration'], run_data['captured_failures'], 
                marker='o', label=f"Run {run_id[:8]}", linewidth=2)
    axes[1].plot(run_data['iteration'], run_data['unique_behaviors'], 
                marker='s', label=f"Run {run_id[:8]}", linewidth=2)

axes[0].set_xlabel('Iteration')
axes[0].set_ylabel('Captured Failures')
axes[0].set_title('RQ1: Effectiveness - Failures Found Over Time')
axes[0].legend()
axes[0].grid(True, alpha=0.3)

axes[1].set_xlabel('Iteration')
axes[1].set_ylabel('Unique Behaviors')
axes[1].set_title('RQ1: Effectiveness - Unique Behaviors Over Time')
axes[1].legend()
axes[1].grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig("general_fuzzers/logs/plots/RQ1_effectiveness.png", dpi=150)
print("✓ Saved: RQ1_effectiveness.png")
plt.close()

# ===== RQ2: Efficiency (Speed Metrics) =====
fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Time to first failure vs total iterations
axes[0].scatter(run_summary['total_iterations'], 
               run_summary['time_to_first_failure_seconds'],
               s=100, alpha=0.6, c=run_summary['captured_failures'], cmap='viridis')
axes[0].set_xlabel('Total Iterations')
axes[0].set_ylabel('Time to First Failure (seconds)')
axes[0].set_title('RQ2: Efficiency - Time to First Failure')
axes[0].grid(True, alpha=0.3)

# Throughput bar chart
for idx, row in run_summary.iterrows():
    axes[1].bar(idx, row['throughput_exec_per_sec'], label=row['mutator'])
axes[1].set_ylabel('Throughput (executions/sec)')
axes[1].set_title('RQ2: Efficiency - Execution Throughput')
axes[1].grid(True, alpha=0.3, axis='y')

plt.tight_layout()
plt.savefig("general_fuzzers/logs/plots/RQ2_efficiency.png", dpi=150)
print("✓ Saved: RQ2_efficiency.png")
plt.close()

# ===== RQ3: Baseline Comparison =====
fig, ax = plt.subplots(figsize=(12, 6))

# Compare mutators/targets
comparison_data = run_summary.groupby(['target', 'mutator']).agg({
    'captured_failures': 'mean',
    'time_to_first_failure_seconds': 'mean',
    'throughput_exec_per_sec': 'mean'
}).reset_index()

x = range(len(comparison_data))
width = 0.25

ax.bar([i - width for i in x], comparison_data['captured_failures'], 
      width, label='Failures', alpha=0.8)
ax.bar(x, comparison_data['time_to_first_failure_seconds'], 
      width, label='Time to 1st Failure (s)', alpha=0.8)
ax.bar([i + width for i in x], comparison_data['throughput_exec_per_sec']/10,  # Scale down for visibility
      width, label='Throughput (exec/s) /10', alpha=0.8)

ax.set_ylabel('Value')
ax.set_title('RQ3: Baseline Comparison - Mutators & Targets')
ax.set_xticks(x)
ax.set_xticklabels([f"{row['target'].split('/')[-1][:15]} ({row['mutator']})" 
                     for _, row in comparison_data.iterrows()], rotation=45, ha='right')
ax.legend()
ax.grid(True, alpha=0.3, axis='y')

plt.tight_layout()
plt.savefig("general_fuzzers/logs/plots/RQ3_comparison.png", dpi=150)
print("✓ Saved: RQ3_comparison.png")
plt.close()

# ===== RQ4: Stability (Mean & Std Dev) =====
fig, axes = plt.subplots(1, 2, figsize=(14, 5))

stability_data = run_summary.groupby(['target', 'mutator']).agg({
    'captured_failures': ['mean', 'std'],
    'time_to_first_failure_seconds': ['mean', 'std']
}).reset_index()

configs = [f"{row[1].split('/')[-1][:12]} ({row[2]})" 
          for _, row in stability_data.iterrows()]

# Failures stability
failures_mean = stability_data['captured_failures']['mean']
failures_std = stability_data['captured_failures']['std'].fillna(0)
axes[0].bar(range(len(configs)), failures_mean, yerr=failures_std, 
           capsize=5, alpha=0.7, color='steelblue')
axes[0].set_ylabel('Captured Failures')
axes[0].set_title('RQ4: Stability - Failures (Mean ± Std)')
axes[0].set_xticks(range(len(configs)))
axes[0].set_xticklabels(configs, rotation=45, ha='right')
axes[0].grid(True, alpha=0.3, axis='y')

# Time to first failure stability
ttff_mean = stability_data['time_to_first_failure_seconds']['mean']
ttff_std = stability_data['time_to_first_failure_seconds']['std'].fillna(0)
axes[1].bar(range(len(configs)), ttff_mean, yerr=ttff_std, 
           capsize=5, alpha=0.7, color='coral')
axes[1].set_ylabel('Time to First Failure (seconds)')
axes[1].set_title('RQ4: Stability - TTFF (Mean ± Std)')
axes[1].set_xticks(range(len(configs)))
axes[1].set_xticklabels(configs, rotation=45, ha='right')
axes[1].grid(True, alpha=0.3, axis='y')

plt.tight_layout()
plt.savefig("general_fuzzers/logs/plots/RQ4_stability.png", dpi=150)
print("✓ Saved: RQ4_stability.png")
plt.close()

print("\n✓ All plots saved to: general_fuzzers/logs/plots/")
print(f"\nData Summary:")
print(f"  Total runs: {len(run_summary)}")
print(f"  Total seeds tested: {len(per_seed)}")
print(f"\nRun Summary Statistics:")
print(run_summary[['target', 'mutator', 'captured_failures', 'time_to_first_failure_seconds', 'throughput_exec_per_sec']].to_string())
