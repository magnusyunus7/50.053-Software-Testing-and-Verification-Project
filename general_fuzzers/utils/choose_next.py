def chooseNext(queue, coverage_tracker=None):
    """
    Select the next seed from the queue based on coverage.
    
    For blackbox targets: prioritize seeds that triggered more unique behaviors.
    For whitebox targets: prioritize seeds that triggered more new lines.
    Falls back to FIFO (queue[0]) if no coverage data is available.

    Primary sort:   branch coverage proxy (unique behaviors per seed)
    Tie-breaker:    line coverage (new lines per seed)
    """
    if not queue:
        return None

    # No coverage data available — fall back to FIFO
    if coverage_tracker is None:
        return queue.pop(0)

    # Score each seed in the queue
    def score(seed):
        seed_bytes = seed if isinstance(seed, bytes) else seed.encode()

        # Primary: how many unique behaviors this seed has triggered
        # (proxy for branch coverage in blackbox mode)
        branch_score = coverage_tracker.seed_branch_counts.get(seed_bytes, 0)

        # Tie-breaker: how many new lines this seed triggered
        # (whitebox line coverage)
        line_score = coverage_tracker.seed_line_counts.get(seed_bytes, 0)

        return (branch_score, line_score)

    best = max(range(len(queue)), key=lambda i: (
        score(queue[i] if isinstance(queue[i], bytes) else queue[i].encode()),
        -i  # FIFO tiebreak when scores are equal
    ))

    return queue.pop(best)