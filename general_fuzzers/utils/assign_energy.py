import math

LOW_ENERGY = 1
HIGH_ENERGY = 50
DEFAULT_ENERGY = 5


def assignEnergy(seed, coverage_tracker=None):
    if coverage_tracker is None:
        return DEFAULT_ENERGY

    seed_key = seed if isinstance(seed, bytes) else seed.encode()

    unique_behaviors = coverage_tracker.seed_branch_counts.get(seed_key, 0)

    energy = DEFAULT_ENERGY * (1 + math.log1p(unique_behaviors))
    #print(f"[AssignEnergy] Unique branches: {unique_behaviors}")
    print(f"[AssignEnergy] Assigning {round(energy)} energy to {seed} for mutation")

    return max(LOW_ENERGY, min(HIGH_ENERGY, round(energy)))
    
def defaultEnergy():
    return DEFAULT_ENERGY