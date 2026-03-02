import ip_fuzzer
import os
import multiprocessing

def AssignEnergy(t):
    return 5

def ChooseNext(SeedQ):
    pass

def IsInteresting(t_prime):
    return False

def IsFailure(result):
    if "Exception" in str(result.stdout):
        return True
    return False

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

if __name__ == "__main__":
    main()