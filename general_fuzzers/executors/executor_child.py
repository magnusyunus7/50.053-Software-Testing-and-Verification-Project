from typing import Protocol, Any

class Executor(Protocol):
    def run(self, inp: Any) -> Any: 
        ...