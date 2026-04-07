from general_fuzzers.core.mutators import SmartMutator

mutator = SmartMutator(flag="all")

test_inputs = {
    "ipv4" : "192.168.1.1",
    "ipv6" : "2001:db8::1",
    "cidr" : "10.0.0.0/8",
    "json" : '{"key": 1, "name": "test"}',
}

for label, sample in test_inputs.items():
    print(f"\n{'='*40}")
    print(f"Type   : {label}")
    print(f"Input  : {sample}")
    print(f"Detected as: {mutator._detect_type(sample)}")
    print()
    for flag in [1, 2, 3, 4]:
        mutator.flag = flag
        result = mutator.mutate(sample.encode())
        print(f"  flag={flag} -> {result}")
