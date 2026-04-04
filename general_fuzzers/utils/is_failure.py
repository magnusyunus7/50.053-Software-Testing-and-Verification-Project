def isFailure(result):
    exit_code = result.get("exit_code", 0)
    stdout = result.get("stdout", b"")
    stderr = result.get("stderr", b"")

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

    if b"Exception" in stdout or b"Exception" in stderr:
        return True
    # print(exit_code, stdout, stderr)
    # print("\n")
    return False