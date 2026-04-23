import math

LOW_ENERGY = 1
HIGH_ENERGY = 50
DEFAULT_ENERGY = 5


def assignEnergy(seed, coverage_tracker=None):
    if coverage_tracker is None:
        return DEFAULT_ENERGY

    seed_key = seed if isinstance(seed, bytes) else seed.encode()

    # WhiteboxCoverage support
    if hasattr(coverage_tracker, 'seed_branch_counts'):
        new_branches = coverage_tracker.seed_branch_counts.get(seed_key, 0)
        energy = DEFAULT_ENERGY + new_branches * 12          # Strong reward for new branches
        energy = min(energy, HIGH_ENERGY)
    else:
        # Blackbox fallback
        unique_behaviors = coverage_tracker.seed_branch_counts.get(seed_key, 0)
        #energy = DEFAULT_ENERGY * (1 + math.log1p(unique_behaviors))
        energy = DEFAULT_ENERGY + unique_behaviors * 12

    print(f"[AssignEnergy] Assigning {round(energy)} energy to {seed} (new branches: {new_branches if 'new_branches' in locals() else unique_behaviors})")
    return max(LOW_ENERGY, round(energy))


def defaultEnergy():
    return DEFAULT_ENERGY