import sys
from argparse import ArgumentParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from buggy_json import loads
from buggy_json.decoder_stv import InvalidityBug, JSONDecodeError, PerformanceBug
from general_fuzzers.utils.whitebox_coverage import WhiteboxCoverage

_FILTER_KEYWORD = "buggy_json"
_DEFAULT_COV_FILE = ".coverage_whitebox.json"
_LOG_FILE = "coverage_log.json"


def build_parser():
    p = ArgumentParser(description="White-box coverage harness")
    p.add_argument("--str-json", help="JSON string to decode")
    p.add_argument("--coverage-file", default=_DEFAULT_COV_FILE)
    p.add_argument("--show-coverage", action="store_true")
    p.add_argument("--show-feedback", action="store_true")
    p.add_argument("--reset-coverage", action="store_true")
    return p


def run_seed(seed: str, tracer: WhiteboxCoverage) -> str:
    tracer.start()
    try:
        result = loads(seed)
        return f"OK: {result!r} (type: {type(result).__name__})"
    except PerformanceBug as e:
        return f"PerformanceBug: {e}"
    except (InvalidityBug, JSONDecodeError) as e:
        return f"InvalidityBug / JSONDecodeError: {e}"
    except Exception as e:
        return f"Unexpected error: {e}"
    finally:
        tracer.stop()


def main():
    args = build_parser().parse_args()
    tracer = WhiteboxCoverage(filter_keyword=_FILTER_KEYWORD)

    if args.reset_coverage:
        for f in (args.coverage_file, _LOG_FILE):
            if Path(f).exists():
                Path(f).unlink()
                print(f"Reset: {f}")
        return

    if Path(args.coverage_file).exists():
        tracer.load(args.coverage_file)

    if not args.str_json:
        print("Error: --str-json is required")
        sys.exit(1)

    print(run_seed(args.str_json, tracer))

    tracer.save(args.coverage_file)
    index = len(Path(_LOG_FILE).exists() and __import__("json").loads(Path(_LOG_FILE).read_text()) or [])
    tracer.log_seed_coverage(args.str_json, _LOG_FILE, index)
    print(f"Coverage logged (index {index})")

    if args.show_coverage:
        tracer.report()
    if args.show_feedback:
        print(tracer.coverage_feedback())


if __name__ == "__main__":
    main()