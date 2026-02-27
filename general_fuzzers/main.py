import ip_fuzzer
import os
import multiprocessing

def AssignEnergy(t):
    return 1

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

    relative_path = "../IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin"

    testcases_ipv4 = ip_fuzzer.ipv4_seeds()
    testcases_ipv6 = ip_fuzzer.ipv6_seeds()

    mutation_func = ip_fuzzer.mutate_ipv4
    run_exe = ip_fuzzer.run_ipv4_parser

    os.chdir(relative_path)

    for t in testcases_ipv4:
        t_prime_ls = []
        energy = AssignEnergy(t)
        for i in range(energy):
            t_prime = t
            while t_prime in t_prime_ls:
                t_prime = mutation_func(t)
            t_prime_ls.append(t_prime)
        processor = multiprocessing.Pool()
        results = processor.map(run_exe, t_prime_ls)
        ResultList += results


if __name__ == "__main__":
    main()