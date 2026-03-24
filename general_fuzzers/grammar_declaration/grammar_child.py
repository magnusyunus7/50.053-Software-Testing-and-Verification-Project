from typing import Protocol, Any

class GrammarChild(Protocol):
    def create(self) -> Any: 
        ...
        
    def mutate(self, parent: Any) -> Any: 
        ...


