class FuzzerConfig:
    def __init__(self, energy=10, max_input_size=1024, timeout=25, radamsa_prob=0.85, deduplicate=True, max_iterations=50):
        self.energy = energy
        self.max_input_size = max_input_size
        self.timeout = timeout
        self.radamsa_prob = radamsa_prob
        self.deduplicate = deduplicate
        self.max_iterations = max_iterations  # hard stop after this many total executions