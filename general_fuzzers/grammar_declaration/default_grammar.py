import random
import pyradamsa

from .grammar_child import GrammarChild

class DefaultGrammar(GrammarChild):
    def __init__(self):
        self.randomiser = pyradamsa.Radamsa()
    
    def create(self):
        return random.randbytes(random.randint(1, 1024))
    
    def mutate(self, parent):
        return self.randomiser.fuzz(parent)