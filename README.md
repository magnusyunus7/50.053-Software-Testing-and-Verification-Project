# STV Fuzzing Project

**Software Testing and Verification - Automated Test Generation & Fuzzing**

This project focuses on the design and implementation of automated test generation (fuzzing) algorithms to discover bugs in real-world applications. The fuzzer targets three different subjects with varying complexity and access levels, demonstrating generalizability across black-box and white-box testing scenarios.

## Project Overview

The fuzzer is designed to automatically generate test inputs, execute target applications, and identify various bug types including:

- **Invalidity Bugs**: Syntactically incorrect inputs
- **Validity Bugs**: Syntactically correct but semantically wrong inputs
- **Performance Bugs**: Inputs causing execution delays
- **Functional Bugs**: Semantically incorrect program behavior
- **Boundary Bugs**: Issues at input range boundaries
- **Reliability Bugs**: Program crashes
- **Bonus/Untracked Bugs**: Non-seeded bugs discovered during fuzzing

## Fuzzing Targets

### 1. JSON Decoder (White-box)
A JSON decoder for stringified JSON with instrumented buggy source code.

- **Input Format**: Stringified JSON
- **Specification**: [RFC 8259](https://datatracker.ietf.org/doc/html/rfc8259)
- **Repository**: [`json-decoder/`](./json-decoder)
- **Complexity**: Medium
- **Access**: Source code provided (buggy + reference)

**Example inputs**: `'{"json":"obj"}'`, `'["foo", {"bar":["baz", null, 1.0, 2]}]'`

### 2. Cidrize (Black-box)
IP address parser that validates and converts inputs to netaddr objects.

- **Input Format**: IPv4/IPv6 addresses, CIDRs, ranges, wildcards
- **Specifications**: [RFC 6864](https://datatracker.ietf.org/doc/rfc6864/) (IPv4), [RFC 2460](https://datatracker.ietf.org/doc/html/rfc2460) (IPv6)
- **Repository**: [`cidrize-runner/`](./cidrize-runner)
- **Complexity**: High (highest LoC)
- **Access**: Binary + reference source code

**Example inputs**: `192.0.2.18`, `192.0.20.64/26`, `192.0.2.170-175`, `192.0.2.8[0-5]`

### 3. IPv4-IPv6-parser (Black-box)
Converts IPv4/IPv6 addresses to 32-bit/128-bit integers.

- **Input Format**: IPv4 and IPv6 address strings
- **Specifications**: [RFC 6864](https://datatracker.ietf.org/doc/rfc6864/) (IPv4), [RFC 2460](https://datatracker.ietf.org/doc/html/rfc2460) (IPv6)
- **Repository**: [`IPv4-IPv6-parser/`](./IPv4-IPv6-parser)
- **Complexity**: Low
- **Access**: Binary + reference source code

**Example inputs**: `192.168.1.1`, `2001:db8::1`, `::192.0.2.33`

## Fuzzer Design Principles

The fuzzer is designed with the following key principles:

1. **Generalizability**: Works across all three targets with minimal modifications
2. **Coverage-Guided**: Uses code coverage feedback to guide input generation
3. **Automated**: Runs continuously without manual intervention
4. **Comprehensive**: Tracks bugs, coverage, and performance metrics
5. **Reproducible**: Saves all crash-inducing inputs for verification

## Evaluation Metrics

The fuzzer is evaluated against the following research questions:

- **RQ1 (Effectiveness)**: Number of unique bugs found, coverage achieved over time
- **RQ2 (Efficiency)**: Time to first crash, average test generation/execution time
- **RQ3 (Baseline Comparison)**: Performance vs. baseline fuzzer (e.g., AFL)
- **RQ4 (Stability)**: Consistency across multiple fuzzing runs

## Getting Started

Each target has its own setup instructions and requirements. Please refer to the individual README files:

- [JSON Decoder Setup](./json-decoder/README.md)
- [Cidrize Setup](./cidrize-runner/README.md)
- [IPv4-IPv6-parser Setup](./IPv4-IPv6-parser/README.md)


## Bug Reporting

All discovered bugs are logged with:
- Bug type classification
- Reproduction steps
- Proof-of-concept inputs
- Stack traces and error messages
- Coverage impact

Bug reports are stored in each target's `logs/` directory.

## Coverage Tracking

Coverage metrics tracked for each target:
- **Line coverage**: Percentage of executed statements
- **Branch coverage**: Percentage of executed branches
- **Combined coverage**: Weighted combination of line and branch coverage

Coverage data is accumulated across fuzzing runs and can be viewed using the `--show-coverage` flag.

## Research Context

This project is part of the Software Testing and Verification course at SUTD. The goal is to:
1. Design and implement novel fuzzing techniques
2. Evaluate effectiveness on diverse real-world targets
3. Compare against baseline fuzzing approaches
4. Demonstrate generalizability across different input formats and program types

## References

- [Fuzzing Book](https://www.fuzzingbook.org/)
- [AFL Whitepaper](https://lcamtuf.coredump.cx/afl/technical_details.txt)
- [RFC 8259 - JSON Specification](https://datatracker.ietf.org/doc/html/rfc8259)
- [RFC 6864 - IPv4 Specification](https://datatracker.ietf.org/doc/rfc6864/)
- [RFC 2460 - IPv6 Specification](https://datatracker.ietf.org/doc/html/rfc2460)

## Contributors

STV Group 4 - Software Testing and Verification, ISTD

- Asli Robin Rufo (1007212)
- Ernest Tan Wei Yan (1006883)
- Foo Chuan Tian (1006854)
- James Bryan Budiono (1007150)
- Magnus Yunus (1008475)

## License

This project is created for educational purposes as part of the STV course.
