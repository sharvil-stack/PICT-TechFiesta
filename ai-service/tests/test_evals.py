import subprocess
import sys
from pathlib import Path


def test_all_scripted_conversations_pass():
    root = Path(__file__).resolve().parent.parent
    out = subprocess.run([sys.executable, "evals/run_evals.py"], cwd=root, capture_output=True, text=True)
    assert out.returncode == 0, out.stdout[-2000:]
    assert " passed" in out.stdout.splitlines()[-1]
