import os
import sys
import subprocess
from .executor_child import Executor

SCRIPT_INTERPRETERS = {
    ".py":  [sys.executable],
    ".sh":  ["bash"],
    ".rb":  ["ruby"],
    ".js":  ["node"],
    ".pl":  ["perl"],
    ".php": ["php"],
}

class DefaultExecutor(Executor):
    def __init__(self, target_program=None, is_script=False, flags=None, timeout=2):
        self.target_program = target_program
        self.args = flags or []
        self.timeout = timeout
        _, ext = os.path.splitext(self.target_program)
        if is_script:
            self.interpreter = SCRIPT_INTERPRETERS.get(ext.lower(), [sys.executable])
        else:
            self.interpreter = None

    def run(self, inp):
        if self.interpreter:
            cmd = self.interpreter + [self.target_program] + self.args
        else:
            cmd = [self.target_program] + self.args

        if isinstance(inp, bytes):
            inp_str = inp.decode(errors="replace").strip()
        else:
            inp_str = str(inp).strip()

        cmd = cmd + [inp_str]
        try:
            result = subprocess.run(
                cmd,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                timeout=self.timeout
            )

            rc = result.returncode
            return {
                "returncode": rc,
                "exit_code":  rc,                                   # alias for blackbox compat
                "stdout": result.stdout.decode(errors="replace"),
                "stderr": result.stderr.decode(errors="replace"),
                "timeout": False,
                "command": cmd,
            }
        except subprocess.TimeoutExpired:
            return {"returncode": -1, "exit_code": -1, "stdout": "", "stderr": "Timeout", "timeout": True, "command": cmd}
        except Exception as e:
            return {"returncode": -1, "exit_code": -1, "stdout": "", "stderr": str(e), "timeout": False, "command": cmd}