"""RUN T18 phase 3: several scans at once against the real server (no model).

    backend\\.venv\\Scripts\\python.exe tools\\t18_load.py --image docagent-t18:base --memory 2g --cpus 2 --scans 10 [--pages 10] [--out E:\\t18\\load]

Starts the backend image in Docker with the stub model and a new SQLite file,
uploads the scans in the same second (one job each), and prints one JSON line:
seconds per job, the most memory used (anonymous memory of the container, sampled
twice a second), processes killed for memory, jobs that failed, and the longest
the health page took. The scans are invented: pages of the blind set drawn as
pictures, each turned and speckled differently so that no two pages are alike."""
from __future__ import annotations

import argparse
import json
import random
import re
import subprocess
import sys
import threading
import time
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLER = r"""
import time
top = 0
while True:
    s = dict(l.split() for l in open('/sys/fs/cgroup/memory.stat'))
    top = max(top, int(s['anon']) + int(s.get('shmem', 0)))
    open('/tmp/peak', 'w').write(str(top))
    time.sleep(0.5)
"""

SEED = """
import json, sys
sys.path.insert(0, ".")
from app.models import SessionLocal
from app.core.tenants import create_tenant
from app.core.auth import hash_password
from app.models.models import User
db = SessionLocal()
create_tenant(db, "load_a", "Load", "load_admin")
u = db.query(User).filter(User.username == "load_admin").one()
u.password_hash = hash_password("Pw-load-123456")
db.commit()
print(json.dumps({"e2e_a": {"username": "load_admin", "password": "Pw-load-123456"}}))
"""


def scans(folder: Path, n: int, pages: int) -> list:
    """n PDFs of pictures, made once."""
    from PIL import Image
    from pdf2image import convert_from_path
    folder.mkdir(parents=True, exist_ok=True)
    out = [folder / f"scan{k:02d}_{pages}.pdf" for k in range(n)]
    if all(p.exists() for p in out):
        return out
    src = sorted((ROOT / "local_docs" / "blindset_v2").glob("VS*.pdf"))[:20]
    base = []
    for p in src:
        base += convert_from_path(str(p), dpi=200)[:2]
    for k, p in enumerate(out):
        rnd, ims = random.Random(1800 + k), []
        for i in range(pages):
            im = base[(k * 3 + i) % len(base)].convert("RGB").rotate(
                rnd.uniform(-0.6, 0.6), resample=Image.BICUBIC, fillcolor="white")
            noise = Image.effect_noise(im.size, 30).convert("RGB")
            ims.append(Image.blend(im, noise, 0.06 + 0.02 * rnd.random()))
        ims[0].save(p, "PDF", resolution=200, save_all=True, append_images=ims[1:], quality=80)
    return out


def sh(*cmd, ok=True, inp=None):
    r = subprocess.run(cmd, capture_output=True, input=inp)
    if ok and r.returncode:
        raise SystemExit(f"{cmd[:3]}: " + r.stderr.decode('utf-8', 'replace')[-1500:])
    return r.stdout.decode("utf-8", "replace").strip()


def call(url, data=None, token=None, files=None, form=False, timeout=120):
    h = {"Authorization": f"Bearer {token}"} if token else {}
    if files:
        b = uuid.uuid4().hex
        body = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="files"; filename="{f.name}"\r\n'
                        f"Content-Type: application/pdf\r\n\r\n".encode() + f.read_bytes() + b"\r\n"
                        for f in files) + f"--{b}--\r\n".encode()
        h["Content-Type"] = f"multipart/form-data; boundary={b}"
    elif data is not None:
        body = json.dumps(data).encode()
        h["Content-Type"] = "application/json"
    else:
        body = None
    with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=h), timeout=timeout) as r:
        raw = r.read()
    return raw if form else json.loads(raw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--memory", default="2g")
    ap.add_argument("--cpus", default="2")
    ap.add_argument("--scans", type=int, default=10)
    ap.add_argument("--pages", type=int, default=10)
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--out", default=r"E:\t18\load")
    ap.add_argument("--limit", type=int, default=3600)
    ap.add_argument("--port", type=int, default=8190)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    files = scans(Path(a.out) / "scans", a.scans, a.pages)
    name = "t18load"
    sh("docker", "rm", "-f", name, ok=False)
    env = {"ENVIRONMENT": "development", "PRIMARY_LLM": "stub", "LLM_FALLBACKS": "", "GEMINI_API_KEY": "",
           "DATABASE_URL": "sqlite:////tmp/load.db", "SECRET_KEY": uuid.uuid4().hex * 2, "STORAGE_BACKEND": "local",
           "BCRYPT_ROUNDS": "4", "RATE_LIMIT_DELAY": "0", "PORT": "8000"}
    env.update(e.split("=", 1) for e in a.env)
    sh("docker", "run", "-d", "--name", name, "--memory", a.memory, "--memory-swap", a.memory, "--cpus", a.cpus,
       "-p", f"127.0.0.1:{a.port}:8000", *[x for k, v in env.items() for x in ("-e", f"{k}={v}")], a.image)
    url, t0 = f"http://127.0.0.1:{a.port}", time.time()
    try:
        while True:
            try:
                call(url + "/health", form=True, timeout=5)
                break
            except Exception:
                if time.time() - t0 > 120:
                    raise SystemExit("the server did not start: " + sh("docker", "logs", "--tail", "30", name, ok=False))
                time.sleep(1)
        creds = json.loads(sh("docker", "exec", "-i", "-w", "/app", name, "python", "-", inp=SEED.encode()).splitlines()[-1])
        # a job that reads a firm's schema needs it written out: done at boot
        sh("docker", "restart", "-t", "5", name)
        for _ in range(120):
            try:
                call(url + "/health", form=True, timeout=5)
                break
            except Exception:
                time.sleep(1)
        time.sleep(15)                              # the models load at boot
        sh("docker", "exec", "-d", name, "python", "-c", SAMPLER)
        time.sleep(2)
        c = creds["e2e_a"]
        tok = call(url + "/api/auth/login", {"username": c["username"], "password": c["password"]})["access_token"]
        idle = int(sh("docker", "exec", name, "cat", "/tmp/peak")) / 2**20
        slow, stop = [0.0], threading.Event()

        def health():
            while not stop.wait(1):
                t = time.time()
                try:
                    call(url + "/health", form=True, timeout=60)
                except Exception:
                    slow.append(999.0)
                slow.append(time.time() - t)
        threading.Thread(target=health, daemon=True).start()
        t0, jobs, done, says = time.time(), {}, {}, {}
        for f in files:
            jobs[call(url + "/api/extract/upload", token=tok, files=[f])["job_id"]] = f.name
        crashed = ""
        while len(done) < len(jobs) and time.time() - t0 < a.limit:
            time.sleep(2)
            for j in jobs:
                if j in done:
                    continue
                try:
                    s = call(f"{url}/api/jobs/{j}", token=tok)
                except Exception as e:
                    if sh("docker", "inspect", "-f", "{{.State.Running}}", name, ok=False) != "true":
                        crashed = f"server stopped after {time.time() - t0:.0f}s ({type(e).__name__})"
                    continue
                m = s.get("progress_message")
                if m and (not says.get(j) or says[j][-1] != m):
                    says.setdefault(j, []).append(m)
                if s["status"] not in ("pending", "processing"):
                    done[j] = (round(time.time() - t0), s["status"], s.get("error_message") or "",
                               s.get("pages_failed"))
            if crashed:
                break
        stop.set()
        total = time.time() - t0
        peak = sh("docker", "exec", name, "cat", "/tmp/peak", ok=False)
        ev = sh("docker", "exec", name, "cat", "/sys/fs/cgroup/memory.events", ok=False)
        ends = sorted(d[0] for d in done.values())
        r = {"image": a.image, "memory": a.memory, "cpus": a.cpus, "scans": a.scans, "pages": a.pages, "env": a.env,
             "seconds": round(total), "s_per_page": round(total / (a.scans * a.pages), 1), "first_done": ends[:1],
             "last_done": ends[-1:], "idle_mb": round(idle), "peak_mb": round(int(peak or 0) / 2**20),
             "oom_kill": re.findall(r"oom_kill (\d+)", ev), "crashed": crashed,
             "restarts": sh("docker", "inspect", "-f", "{{.State.OOMKilled}}", name, ok=False),
             "not_completed": {jobs[j]: d for j, d in done.items() if d[1] != "completed" or d[3]},
             "never_done": [jobs[j] for j in jobs if j not in done], "health_worst_s": round(max(slow), 1)}
        print(json.dumps(r), flush=True)
        with open(Path(a.out) / "results.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(r) + "\n")
        tag = f"{a.image.split(':')[-1]}_{a.memory}_{a.scans}"
        (Path(a.out) / f"{tag}.says.json").write_text(json.dumps(says, indent=1), encoding="utf-8")
        (Path(a.out) / f"{tag}.log").write_text(sh("docker", "logs", name, ok=False), encoding="utf-8")
    finally:
        sh("docker", "rm", "-f", name, ok=False)


if __name__ == "__main__":
    main()
