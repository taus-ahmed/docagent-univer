r"""RUN T21: t21_word_loss for the workbooks two folders SHARE (a part rebuild):
counts of words and figures lost that Layout check does not list.

    python tools\t21_org_word_sub.py BEFORE AFTER --kind regular
"""
import subprocess, sys, re
from pathlib import Path
r = subprocess.run([sys.executable, str(Path(__file__).with_name("t21_word_loss.py")), *sys.argv[1:]], capture_output=True)
t = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
bad = [x for x in re.findall(r"NOT LISTED on Layout check: (\[.*\])", t) if x != "[]"]
print("workbooks with words lost and not listed:", len(bad), bad[:3])
print("figures lost:", [x[:90] for x in re.findall(r"figures lost: (\[\(.*\])", t)])
print(t.strip().splitlines()[-1][:200])
