
class FuzzerConfig:
    def __init__(self, max_input_size=1024, timeout=25, deduplicate=True,
                 max_iterations=500, max_time_seconds=None, max_queue_size=300):
        self.max_input_size = max_input_size
        self.timeout = timeout
        self.deduplicate = deduplicate
        self.max_iterations = max_iterations
        self.max_time_seconds = max_time_seconds
        self.max_queue_size = max_queue_size
    
    