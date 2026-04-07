import pyradamsa

class RadamsaMutator:
    def __init__(self):
        self.radamsa = pyradamsa.Radamsa()

    def mutate(self, item):
        return self.radamsa.fuzz(item)