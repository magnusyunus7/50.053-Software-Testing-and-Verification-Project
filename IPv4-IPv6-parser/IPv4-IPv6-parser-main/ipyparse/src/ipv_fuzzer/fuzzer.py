import random
import string
import sys
sys.path.insert(0, r"C:\Users\Asus\Desktop\My code\STVproject\ipyparse\src")

import warnings
warnings.filterwarnings("ignore")

from pyparsing import ParseException
from ipyparse.ipv4 import IPv4
from ipyparse.ipv6 import IPv6_WholeString

def parse_ipv4(ip):
    try:
        result = IPv4.parseString(ip, parseAll=True)
        return "OK", str(result)
    except ParseException:
        return "INVALID", ""
    except Exception as e:
        return "BUG", str(e)

def parse_ipv6(ip):
    try:
        result = IPv6_WholeString.parseString(ip, parseAll=True)
        return "OK", str(result)
    except ParseException:
        return "INVALID", ""
    except Exception as e:
        return "BUG", str(e)

def random_input(length=20):
    return ''.join(random.choice(string.printable) for _ in range(length))

def sanity_check():
    print("=== SANITY CHECK ===")
    for label, fn, ip in [
        ("IPv4", parse_ipv4, "192.168.0.1"),
        ("IPv6", parse_ipv6, "2001:db8::1"),
    ]:
        status, out = fn(ip)
        print(f"{label}: {ip} | Status: {status}")
        assert status == "OK", f"Valid {label} failed! {out}"
    print("===================\n")

sanity_check()

bugs_found = []

for i in range(10):
    ip_test = random_input()
    for label, fn in [("IPv4", parse_ipv4), ("IPv6", parse_ipv6)]:
        status, out = fn(ip_test)
        print(f"Test {i+1} | {label} | Status: {status} | Input: {repr(ip_test)}")
        if status == "BUG":
            bugs_found.append((label, ip_test, out))
            print(f"  [BUG] {out}")

print(f"\n=== Done. {len(bugs_found)} bug(s) found in 10 tests ===")