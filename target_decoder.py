import sys
import os
sys.path.insert(0, "/mnt/c/Users/Ernes/Documents/GitHub/STV_Grp4")
sys.path.insert(0, "/mnt/c/Users/Ernes/Documents/GitHub/STV_Grp4/json-decoder/json-decoder-main")

from buggy_json import decoder_stv
from general_fuzzers.utils.whitebox_tracer import make_tracer

TARGET_FILE = "/mnt/c/Users/Ernes/Documents/GitHub/STV_Grp4/json-decoder/json-decoder-main/buggy_json/decoder_stv.py"

def main():
    input_data = sys.stdin.read()
    decoder = decoder_stv.JSONDecoder()

    tracer, covered_lines = make_tracer(TARGET_FILE)
    sys.settrace(tracer)

    try:
        result = decoder.decode(input_data)
        print(f"Decoded : {result}")
        exit_code = 0
    except decoder_stv.PerformanceBug as e:
        print(f"PerformanceBug: {e}", file=sys.stderr)
        exit_code = 1
    except decoder_stv.InvalidityBug as e:
        print(f"InvalidityBug: {e}", file=sys.stderr)
        exit_code = 1
    except decoder_stv.JSONDecodeError:
        exit_code = 0
    except Exception as e:
        print(f"Unexpected: {e}", file=sys.stderr)
        exit_code = 1
    finally:
        sys.settrace(None)
        print(f"COVERED_LINES:{sorted(covered_lines)}", file=sys.stderr)
        print(f"TOTAL_LINES_HIT:{len(covered_lines)}", file=sys.stderr)

    sys.exit(exit_code)

if __name__ == "__main__":
    main()