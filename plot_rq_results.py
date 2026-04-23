import os
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

# Setup directories
PER_SEED_PATH = "general_fuzzers/logs/per_seed_trace.csv"
RUN_SUMMARY_PATH = "general_fuzzers/logs/run_summary.csv"
PLOTS_DIR = "general_fuzzers/logs/plots"
os.makedirs(PLOTS_DIR, exist_ok=True)

plt.style.use("seaborn-v0_8-whitegrid")

def _to_num(df, cols):
    for col in cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df

def _load_data():
    per_seed = pd.read_csv(PER_SEED_PATH)
    run_summary = pd.read_csv(RUN_SUMMARY_PATH)

    # Clean numeric columns
    per_seed = _to_num(per_seed, ["iteration", "elapsed_seconds", "unique_behaviors"])
    run_summary = _to_num(run_summary, [
        "captured_failures", "unique_behaviors", "time_to_first_failure_seconds",
        "avg_generation_seconds", "avg_execution_seconds"
    ])
    
    # Setup labeling
    run_summary["mode"] = run_summary["is_script"].apply(lambda x: "whitebox" if x else "blackbox")
    run_summary["target_short"] = run_summary["target"].apply(lambda x: os.path.basename(str(x))[:18])
    run_summary["setup"] = run_summary["mode"] + " / " + run_summary["mutator"].astype(str)
    
    # Map metadata to per_seed for line plots
    meta = run_summary.set_index('run_id')[['setup', 'target_short']].to_dict('index')
    per_seed['setup'] = per_seed['run_id'].map(lambda x: meta.get(x, {}).get('setup'))
    
    return per_seed, run_summary

def plot_rq1(per_seed):
    """RQ1: Effectiveness (Time vs Coverage) - Clear legend outside plot"""
    setups = per_seed['setup'].dropna().unique()
    plt.figure(figsize=(12, 7))
    max_t = per_seed['elapsed_seconds'].max()
    t_bins = np.linspace(0, max_t, 100)
    
    # Distinct styles
    colors = plt.cm.tab10(np.linspace(0, 1, len(setups)))
    styles = ['-', '--', ':', '-.']
    
    for i, setup in enumerate(setups):
        setup_df = per_seed[per_seed['setup'] == setup]
        curves = [np.interp(t_bins, r['elapsed_seconds'], r['captured_failures'], left=0) 
                  for _, r in setup_df.groupby('run_id')]
        if curves:
            plt.plot(t_bins, np.mean(curves, axis=0), label=setup, 
                     color=colors[i], linestyle=styles[i % len(styles)], linewidth=2.5)
            
    plt.title("RQ1: Effectiveness (Averaged Unique Crashes over Time)", fontsize=16, fontweight='bold', pad=20)
    plt.xlabel("Time (seconds)", fontsize=12); plt.ylabel("Averaged Unique Crashes", fontsize=12)
    plt.legend(title="Fuzzer Configurations", loc='upper left', bbox_to_anchor=(1.02, 1), fontsize=10)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "RQ1_Effectiveness.png"), dpi=200, bbox_inches='tight')
    plt.close()

def plot_rq2(run_summary):
    """RQ2: Efficiency Components Table"""
    efficiency = run_summary.groupby('setup').agg({
        'time_to_first_failure_seconds': 'mean',
        'avg_generation_seconds': 'mean',
        'avg_execution_seconds': 'mean'
    }).reset_index()
    efficiency.columns = ['Configuration', 'TTFF (s)', 'Gen Time (s)', 'Exec Time (s)']
    
    fig, ax = plt.subplots(figsize=(12, 2 + 0.6 * len(efficiency)))
    ax.axis('off')
    table_data = [[row[0], f"{row[1]:.3f}", f"{row[2]:.5f}", f"{row[3]:.5f}"] for row in efficiency.values]
    table = ax.table(cellText=table_data, colLabels=efficiency.columns, loc='center', cellLoc='center')
    table.auto_set_font_size(False); table.set_fontsize(11); table.scale(1.1, 2.2)
    plt.title("RQ2: Efficiency Components (Averages)", fontsize=14, fontweight='bold', pad=30)
    plt.savefig(os.path.join(PLOTS_DIR, "RQ2_Efficiency.png"), dpi=200, bbox_inches='tight')
    plt.close(fig)
    plt.close()

def plot_rq3(run_summary):
    """RQ3: Comparison - Bar chart per target (Slide 15 Style)"""
    comp = run_summary.groupby(['target_short', 'setup'])['captured_failures'].mean().unstack()
    comp.plot(kind='bar', figsize=(12, 7), width=0.8)
    plt.title("RQ3: Baseline Comparison (Mean Crashes per Target)", fontsize=16, fontweight='bold', pad=20)
    plt.ylabel("Mean Captured Failures"); plt.xticks(rotation=20, ha='right')
    plt.legend(title="Setup", bbox_to_anchor=(1.02, 1), loc='upper left')
    plt.grid(True, axis='y', alpha=0.3)
    plt.tight_layout()
    plt.savefig(os.path.join(PLOTS_DIR, "RQ3_Comparison.png"), dpi=200, bbox_inches='tight')
    plt.close()

def plot_rq4(run_summary):
    """RQ4: Stability - Campaign-wise (Slide 20 Style)"""
    targets = run_summary['target_short'].dropna().unique()
    for target in targets:
        target_df = run_summary[run_summary['target_short'] == target]
        for setup in target_df['setup'].unique():
            sdf = target_df[target_df['setup'] == setup]
            if 'start_time' in sdf.columns:
                sdf = sdf.sort_values('start_time')
            else:
                sdf = sdf.reset_index(drop=True)
            print(f"  target={target}, setup={setup}, rows={len(sdf)}")
            if len(sdf) < 2: continue
            sessions = [f"Session #{i+1}" for i in range(len(sdf))]
            x = np.arange(len(sessions))
            fig, ax1 = plt.subplots(figsize=(10, 6))
            ax1.bar(x - 0.17, sdf['captured_failures'], 0.35, label='Unique Crashes', color='tab:red', alpha=0.7)
            ax1.set_ylabel('# Unique Crashes', color='tab:red', fontweight='bold')
            ax2 = ax1.twinx()
            ax2.bar(x + 0.17, sdf['unique_behaviors'], 0.35, label='Interesting Tests', color='tab:blue', alpha=0.7)
            ax2.set_ylabel('# Interesting Tests', color='tab:blue', fontweight='bold')
            ax1.set_xticks(x); ax1.set_xticklabels(sessions)
            plt.title(f"RQ4: Stability - {setup} (Target: {target})", fontweight='bold')
            plt.savefig(os.path.join(PLOTS_DIR, f"RQ4_Stability_{target}_{setup.replace('/','_')}.png"), dpi=200)
            plt.close(fig)
    plt.close()

def main():
    per_seed, run_summary = _load_data()
    plot_rq1(per_seed)
    plot_rq2(run_summary) # Restore RQ2 call
    plot_rq3(run_summary)
    plot_rq4(run_summary)
    print("Done. All RQ plots (1-4) saved to logs/plots/")

if __name__ == "__main__":
    main()