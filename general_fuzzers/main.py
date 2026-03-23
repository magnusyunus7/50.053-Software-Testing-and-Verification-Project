import ip_fuzzer
import os
import multiprocessing
import pyradamsa

def AssignEnergy(t):
    return 2

def ChooseNext(SeedQ):
    pass

def IsInteresting(t_prime):
    return True

def IsFailure(result):
    if "Exception" in str(result.stdout):
        return True
    return False

def TestProgram():
    pass

def fuzzer_function(Program, Box_Type, Seedlist=[]):
    rad = pyradamsa.Radamsa()

    results = {"Bug":[], "Bugfree":[]}
    if Program and Box_Type == "Black":
        valid_inp = False
        new_inp = None
        while not valid_inp and len(Seedlist) == 0:
            # TODO: generate completely random input until valid input found
            new_inp = 0
        final_seed_Q = []
        all_seeds_list = []
        if len(Seedlist) == 0:
            final_seed_Q.append(new_inp)
        final_seed_Q.extend(Seedlist)
        all_seeds_list.extend(Seedlist)
        while len(final_seed_Q) > 0:
            item = final_seed_Q.pop(0)
            print(f"Testing {item}")
            Energy = AssignEnergy(item)
            for _ in range(Energy):
                if isinstance(item, str):
                    mutated = rad.fuzz(item.encode('ASCII'))
                elif isinstance(item, bytes):
                    mutated = rad.fuzz(item)

                if IsInteresting(mutated) and mutated not in all_seeds_list:
                    final_seed_Q.append(mutated)
                    all_seeds_list.append(mutated)
            item_result = Program(item)
            if not item_result[0].stderr:
                print(f"Input {item} works!")
                results["Bugfree"].append(item_result)
            else:
                print(f"Input {item} produced a bug!")
                results["Bug"].append(item_result)

    
    elif Program and Box_Type == "White":
        '''
        TODO: WHITE BOX TESTING
        PSEUDOCODE:
        Coverage = {“Line_Number” : Number of time ran}
        Init(Coverage.py) as instrumentation
        Vars = random_init_Variables()
        use Vars to do Concolic_Exec(Program, Vars)
        Update Coverage dictionary with extracted execution maps during Concolic
        '''
        pass

def main():
    FailureQ = []
    SeedQ = []
    ResultList = []
    TimestampList = []
    MutationList = []

    cwd = os.getcwd()
    relative_path = "../IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin"

    MODE = "ipv6"   # change to "ipv4" if needed

    if MODE == "ipv4":
        testcases = ip_fuzzer.ipv4_seeds()
        mutation_func = ip_fuzzer.mutate_ipv4
        run_exe = ip_fuzzer.run_ipv4_parser
    else:
        testcases = ip_fuzzer.ipv6_seeds()
        mutation_func = ip_fuzzer.mutate_ipv6
        run_exe = ip_fuzzer.run_ipv6_parser

    os.chdir(relative_path)

    fuzzer_function(run_exe, "Black", testcases)
    '''
    for t in testcases:
        t_prime_ls = []
        energy = AssignEnergy(t)

        for i in range(energy):
            t_prime = t
            while t_prime in t_prime_ls:
                t_prime = mutation_func(t)
            t_prime_ls.append(t_prime)

        with multiprocessing.Pool(processes=multiprocessing.cpu_count()) as pool:
            results = pool.map(run_exe, t_prime_ls)

        for result in results:
            ResultList += [result[0]]
            TimestampList += [result[1]]

        MutationList += t_prime_ls

    os.chdir(cwd)

    if not os.path.exists("logs"):
        os.mkdir("logs")

    os.chdir("logs")

    with open("tracebacks.log", "a") as outfile:
        out_str = ""
        for i in range(len(ResultList)):
            err = ResultList[i].stderr.decode("utf-8")
            time_str = TimestampList[i]
            if err:
                out_str += "="*100
                out_str += f"\nTimestamp: {time_str}\n"
                out_str += f"Input: {MutationList[i]}\n"
                out_str += "\nTraceback:\n"
                out_str += err
                out_str += "\n\n"

        outfile.write(out_str)
    '''

if __name__ == "__main__":
    main()