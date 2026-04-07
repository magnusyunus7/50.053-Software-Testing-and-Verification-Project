def isFailure(result):
    # Accept both "returncode" (whitebox executor) and "exit_code" (blackbox executor)
    exit_code = result.get("exit_code", result.get("returncode", 0))
    stdout = result.get("stdout", "")
    stderr = result.get("stderr", "")
    # Normalise bytes to str so the "Exception" check works for both executor formats
    if isinstance(stdout, bytes):
        stdout = stdout.decode(errors="replace")
    if isinstance(stderr, bytes):
        stderr = stderr.decode(errors="replace")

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
    #print(exit_code, stdout, stderr)
    #print("\n")
    return False