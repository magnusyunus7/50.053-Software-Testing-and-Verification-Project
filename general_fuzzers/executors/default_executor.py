import subprocess
from .executor_child import Executor

class DefaultExecutor(Executor):
    def __init__(self, target_program = None):
        self.target_program = target_program

    def run(self, inp):
        if isinstance(inp, str):
            inp = inp.encode('utf-8')

        try:
            result = subprocess.run(
                [self.target_program],
                input=inp,
                capture_output=True,
                timeout=2
            )
            
            return {
                "exit_code": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "timeout": False
            }

        except subprocess.TimeoutExpired:
            return {"exit_code": -1, "stdout": b"", "stderr": b"", "timeout": True}
        except Exception as e:
            return {"exit_code": -1, "stdout": b"", "stderr": str(e).encode(), "timeout": False}