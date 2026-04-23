import sys
import os
import subprocess

def assign_executables(os_str):
    match os_str:
        case "win32":
            print("Detected OS: Windows")
            ipv4_parser_name = "win_ipv4_parser.exe"
            ipv6_parser_name = "win_ipv6_parser.exe"
        case "darwin":
            print("Detected OS: Mac OS")
            ipv4_parser_name = "mac-ipv4-parser"
            ipv6_parser_name = "mac-ipv6-parser"
        case "linux":
            print("Detected OS: Linux")
            ipv4_parser_name = "linux-ipv4-parser"
            ipv6_parser_name = "linux-ipv6-parser"
    return ipv4_parser_name, ipv6_parser_name


def main():
    with open("testcases_ipv4.txt", "r") as infile_ipv4:
        testcases_ipv4 = infile_ipv4.read().split("\n")
    
    with open("testcases_ipv6.txt", "r") as infile_ipv6:
        testcases_ipv6 = infile_ipv6.read().split("\n")
    
    relative_path = "../../../bin"
    ipv4_exe_path, ipv6_exe_path = assign_executables(sys.platform)
    
    os.chdir(relative_path)

    for test in testcases_ipv4:
        print(f"Testing {test}", end="")
        result = os.system(f"./{ipv4_exe_path} --ipstr {test}\n")
        print()
    

if __name__ == "__main__":
    main()