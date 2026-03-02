import sys
import os
import subprocess
import multiprocessing
import random
import datetime

def ipv4_seeds():
    with open("testcases_ipv4.txt", "r") as infile_ipv4:
        testcases_ipv4 = infile_ipv4.read().split("\n")
    return testcases_ipv4

def ipv6_seeds():
    with open("testcases_ipv6.txt", "r") as infile_ipv6:
        testcases_ipv6 = infile_ipv6.read().split("\n")
    return testcases_ipv6

def run_ipv4_parser(address):
    
    relative_path = "../IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin"
    ipv4_exe_path, ipv6_exe_path = assign_executables(sys.platform)
    
    print(f"Testing {address}...")
    #os.chdir(relative_path)
    current_time = datetime.datetime.now()
    result = subprocess.run([f"./{ipv4_exe_path}", "--ipstr", address], capture_output=True)
    #print(f"STDOUT {address}:\n{result.stdout}")
    #print(f"STDERR {address}:\n{result.stderr}")
    #print(f"{address} code: {result.returncode}")
    '''
    if "Exception" in str(result.stdout):
        print(f"{address} failed!")
    else:
        print(f"{address} success!")
    '''

    return result, current_time

def run_ipv6_parser(address):
    ipv4_exe_path, ipv6_exe_path = assign_executables(sys.platform)
    current_time = datetime.datetime.now()
    result = subprocess.run(
        [f"./{ipv6_exe_path}", "--ipstr", address],
        capture_output=True
    )
    return result, current_time

def assign_executables(os_str):
    match os_str:
        case "win32":
            #print("Detected OS: Windows\n")
            ipv4_parser_name = "win_ipv4_parser.exe"
            ipv6_parser_name = "win_ipv6_parser.exe"
        case "darwin":
            #print("Detected OS: Mac OS\n")
            ipv4_parser_name = "mac-ipv4-parser"
            ipv6_parser_name = "mac-ipv6-parser"
        case "linux":
            #print("Detected OS: Linux\n")
            ipv4_parser_name = "linux-ipv4-parser"
            ipv6_parser_name = "linux-ipv6-parser"
    return ipv4_parser_name, ipv6_parser_name

def mutate_ipv4(t):
    octet_ls = t.split(".")
    mut_type = random.choice(["length", "format", "range"])
    match mut_type:
        case "length":
            octet_ls.append(str(random.randint(0, 255)))
            t_prime = ".".join(octet_ls)
        case "format":
            dot_ls = []
            t_prime_ls = list(t)
            for i in range(len(t_prime_ls)):
                if t_prime_ls[i] == ".":
                    dot_ls.append(i)
            t_prime_ls[random.choice(dot_ls)] += "."
            t_prime = "".join(t_prime_ls)

        case "range":
            octet_ls[random.randint(0, len(octet_ls)-1)] = random.choice(["-1", "256", "0", "255"])
            t_prime = ".".join(octet_ls)
    return t_prime

def mutate_ipv6(t):
    mut_type = random.choice(["length", "format", "range", "compression"])

    has_ipv4 = "." in t

    if has_ipv4:
        ipv6_part, ipv4_part = t.rsplit(":", 1)
    else:
        ipv6_part = t
        ipv4_part = None

    hextet_ls = ipv6_part.split(":")

    match mut_type:

        case "length":
            hextet_ls.append(format(random.randint(0, 65535), "x"))
            t_prime = ":".join(hextet_ls)

        case "format":
            t_ls = list(t)
            colon_positions = [i for i, c in enumerate(t_ls) if c == ":"]
            if colon_positions:
                pos = random.choice(colon_positions)
                t_ls[pos] += ":"
            t_prime = "".join(t_ls)

        case "range":
            if hextet_ls:
                idx = random.randint(0, len(hextet_ls)-1)
                hextet_ls[idx] = random.choice(["gggg", "12345", "-1", "zzzz"])
            t_prime = ":".join(hextet_ls)

        case "compression":
            if "::" in t:
                t_prime = t.replace("::", ":::", 1)
            else:
                insert_pos = random.randint(0, len(hextet_ls))
                hextet_ls.insert(insert_pos, "")
                hextet_ls.insert(insert_pos, "")
                t_prime = ":".join(hextet_ls)

    if has_ipv4 and mut_type != "format":
        t_prime = t_prime + ":" + ipv4_part

    return t_prime

def main():
    testcases_ipv4 = ipv4_seeds()
    testcases_ipv6 = ipv6_seeds()
    print(testcases_ipv4)
    
    #relative_path = "../IPv4-IPv6-parser/IPv4-IPv6-parser-main/bin"
    ipv4_exe_path, ipv6_exe_path = assign_executables(sys.platform)
    curr = testcases_ipv4[2]
    print(curr)
    for i in range(50):
        curr = mutate_ipv4(curr)
        print(curr)
    '''
    p = multiprocessing.Pool()
    results = p.map(run_ipv4_ipv6_parser, testcases_ipv4)
    for result in results:
        if result.returncode == 0:
            print(result)
    #print(results)
    '''

    '''
    for test in testcases_ipv4:
        print(f"Testing {test}", end="")
        result = os.system(f"./{ipv4_exe_path} --ipstr {test}\n")
    '''
    

if __name__ == "__main__":
    main()