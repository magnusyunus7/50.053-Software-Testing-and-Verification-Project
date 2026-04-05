def isFailure(result):
    exit_code = result.get("returncode", 0)
    stdout = result.get("stdout", "")
    stderr = result.get("stderr", "")

    if exit_code < 0:
        print(f"CRASH DETECTED (Signal: {exit_code})")
        print(stdout, stderr)
        print("\n")
        return True

    if result.get("timeout", False):
        print("TIMEOUT DETECTED")
        print(stdout, stderr)
        print("\n")
        return True

    if "Exception" in stdout or "Exception" in stderr:  # removed b prefix
        return True
    print(exit_code, stdout, stderr)
    print("\n")
    return False