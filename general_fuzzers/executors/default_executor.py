import subprocess
import sys
from .executor_child import Executor


class DefaultExecutor(Executor):
    def __init__(self, target_program=None, flags=None, timeout=2):
        self.target_program = target_program
        self.args = flags or []
        self.timeout = timeout

    def run(self, inp):
        if isinstance(inp, str):
            inp = inp.encode('utf-8')
        # Prepend the current Python interpreter for .py targets so they run correctly
        if self.target_program.endswith(".py"):
            cmd = [sys.executable, self.target_program] + self.args
        else:
            cmd = [self.target_program] + self.args
        try:
            result = subprocess.run(cmd + [inp],capture_output=True,timeout=self.timeout,)
            return {
                "exit_code": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "timeout": False,
                "command": cmd
            }
        except subprocess.TimeoutExpired:
            return {
                "exit_code": -1,
                "stdout": b"",
                "stderr": b"",
                "timeout": True,
                "command": cmd
            }

        except Exception as e:
            return {
                "exit_code": -1,
                "stdout": b"",
                "stderr": str(e).encode(),
                "timeout": False,
                "command": cmd
            }