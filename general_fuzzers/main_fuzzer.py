ENERGY = 10

def fuzzer_function(Program, Box_Type, Seedlist=[]):
    import pyradamsa
    rad = pyradamsa.Radamsa()
    if Box_Type == "Black":
        valid_inp = False
        new_inp = None
        while not valid_inp and len(Seedlist) == 0:
            # generate completely random input until valid input found
            new_inp = 0
    final_seed_Q = []
    if len(Seedlist) == 0:
        final_seed_Q.append(new_inp)
    final_seed_Q.extend(Seedlist)
    while len(final_seed_Q) > 0:
        item = final_seed_Q.pop(0)
        Energy = 
    elif Box_Type == "White":
        pass