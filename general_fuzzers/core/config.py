class FuzzerConfig:
    def __init__(self, energy=5, max_input_size=1024, timeout=25, deduplicate=True,
                 max_iterations=50, max_time_seconds=None, max_queue_size=300):
        self.energy = energy
        self.max_input_size = max_input_size
        self.timeout = timeout
        self.deduplicate = deduplicate
        self.max_iterations = max_iterations
        self.max_time_seconds = max_time_seconds
        self.max_queue_size = max_queue_size