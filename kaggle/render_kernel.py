# Runs ON Kaggle (pushed by .github/workflows/kaggle-render.yml via kaggle/make_kernel.py).
# Unpacks the embedded Remotion project, installs Node + deps, renders, and leaves only
# out.mp4 + timing.json + render.log in /kaggle/working (Kaggle's saved output). All work files live in /tmp.
import base64, io, json, os, shutil, subprocess, sys, tarfile, time, urllib.request

PAYLOAD = "__PAYLOAD__"
JOB = json.loads(base64.b64decode("__JOB__"))  # {"entry":..., "comp":..., "frames": "0-59" or ""}
OUT = "/kaggle/working"
PROJ = "/tmp/proj"
NODE_VER = "v22.12.0"
LOG = open(f"{OUT}/render.log", "w")
T = {"started": time.time(), "cpus": os.cpu_count()}

def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); LOG.write(s + "\n"); LOG.flush()

def sh(cmd, check=True, **kw):
    log("$", cmd)
    # stream output line by line so the Kaggle log shows live progress ("Rendered 400/1722")
    p = subprocess.Popen(cmd, shell=True, cwd=kw.get("cwd", PROJ), env=ENV, text=True,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    last = 0
    for line in p.stdout:
        line = line.rstrip()
        if "Rendered" in line or "Encoded" in line:  # throttle progress lines to one per 20 s
            if time.time() - last < 20: continue
            last = time.time()
        log(line)
    rc = p.wait()
    if check and rc:
        raise SystemExit(f"failed ({rc}): {cmd}")
    return rc

def step(name, fn):
    t = time.time(); fn(); T[name] = round(time.time() - t, 1); log(f"== {name}: {T[name]} s")

ENV = dict(os.environ)
os.makedirs(PROJ, exist_ok=True)
tarfile.open(fileobj=io.BytesIO(base64.b64decode(PAYLOAD)), mode="r:gz").extractall(PROJ)

CACHE = "/kaggle/input/stickman-tools/tools.tar.gz"
def cached():
    # Reuse the prebuilt tools only if they were built from this exact package-lock.json.
    import hashlib
    if not os.path.exists(CACHE): return False
    sh(f"tar xzf {CACHE} -C /tmp lock.sha", cwd="/tmp", check=False)
    want = hashlib.sha256(open(f"{PROJ}/package-lock.json", "rb").read()).hexdigest()
    if not os.path.exists("/tmp/lock.sha") or open("/tmp/lock.sha").read().strip() != want:
        log("tools cache: package-lock changed, installing normally"); return False
    sh(f"tar xzf {CACHE} -C /tmp node-{NODE_VER}-linux-x64 && tar xzf {CACHE} -C {PROJ} node_modules", cwd="/tmp")
    log("tools cache: used"); return True

def node():
    if cached():
        ENV["PATH"] = f"/tmp/node-{NODE_VER}-linux-x64/bin:" + ENV["PATH"]; T["cache"] = 1; return
    url = f"https://nodejs.org/dist/{NODE_VER}/node-{NODE_VER}-linux-x64.tar.xz"
    urllib.request.urlretrieve(url, "/tmp/node.tar.xz")
    sh("tar xJf /tmp/node.tar.xz -C /tmp && rm /tmp/node.tar.xz", cwd="/tmp")
    ENV["PATH"] = f"/tmp/node-{NODE_VER}-linux-x64/bin:" + ENV["PATH"]
    sh("node -v && nvidia-smi -L || true", check=False)

def deps():
    if not T.get("cache"): sh("npm ci --no-audit --no-fund")
    # Chrome headless shell system libs (no-op where already present)
    sh("(apt-get install -y -qq libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libxkbcommon0 libxcomposite1 "
       "libxdamage1 libxrandr2 libgbm1 libpango-1.0-0 libasound2 >/dev/null 2>&1 || "
       "(apt-get update -qq && apt-get install -y -qq libnss3 libgbm1 libxkbcommon0 libasound2 >/dev/null 2>&1)) || true", check=False)
    sh("npx remotion browser ensure")  # no-op when the cached node_modules already holds the browser

def render(gl, frames, out):
    f = f"--frames={frames}" if frames else ""
    return sh(f"npx remotion render {JOB['entry']} {JOB['comp']} {out} {f} --gl={gl} "
              f"--concurrency={JOB.get('concurrency', 1)} --timeout=600000 --log=info", check=False)

GL = {"gl": None}
def probe():
    # concurrency=1 by default: pipeline rule, two WebGL tabs in one browser made flicker/garbage frames.
    # Try GPU (angle-egl) first, fall back to software GL; keep the faster one that works.
    best = None
    sh("npx remotion gpu --gl=angle-egl 2>&1 | head -40", check=False)  # shows whether Chrome sees the T4 or falls back to SwiftShader
    # CPU session (no nvidia-smi): only software GL works, skip the slow GPU probes
    for gl in (["angle-egl", "angle", "swangle"] if shutil.which("nvidia-smi") else ["swangle"]):
        t = time.time(); rc = render(gl, "0-29", "/tmp/probe.mp4"); dt = round(time.time() - t, 1)
        T[f"probe_{gl}"] = dt if rc == 0 else f"fail rc={rc}"
        if rc == 0 and (best is None or dt < best[1]): best = (gl, dt)
    if not best: raise SystemExit("no GL backend worked")
    GL["gl"] = best[0]; T["gl"] = best[0]

CHUNK = 300
def total_frames():
    # ask Remotion for the composition length (last line of `compositions` output holds "<id> <fps> <WxH> <frames> (..)")
    p = subprocess.run(f"npx remotion compositions {JOB['entry']} --gl={GL['gl']}", shell=True, cwd=PROJ,
                       env=ENV, text=True, capture_output=True)
    for line in p.stdout.splitlines():
        parts = line.split()
        if parts and parts[0] == JOB["comp"]:
            return int(next(x for x in parts[3:] if x.isdigit()))
    raise SystemExit("could not read composition length:\n" + p.stdout[-2000:] + p.stderr[-2000:])

def full():
    # Render in 300-frame chunks into /kaggle/working/chunks so an error keeps the finished parts, then join losslessly.
    if JOB.get("frames"):
        a, b = map(int, JOB["frames"].split("-"))
    else:
        a, b = 0, total_frames() - 1
    os.makedirs(f"{OUT}/chunks", exist_ok=True)
    parts = []
    for s0 in range(a, b + 1, CHUNK):
        s1 = min(s0 + CHUNK - 1, b)
        f = f"{OUT}/chunks/c{s0:05d}.mp4"
        t = time.time()
        if render(GL["gl"], f"{s0}-{s1}", f):
            raise SystemExit(f"render failed in frames {s0}-{s1} (finished chunks kept in chunks/)")
        log(f"== chunk {s0}-{s1} of {a}-{b}: {round(time.time()-t)} s")
        parts.append(f)
    open("/tmp/list.txt", "w").write("".join(f"file '{x}'\n" for x in parts))
    sh(f"npx remotion ffmpeg -y -f concat -safe 0 -i /tmp/list.txt -c copy {OUT}/out.mp4")
    shutil.rmtree(f"{OUT}/chunks")

try:
    step("node", node); step("deps", deps); step("probe", probe); step("render", full)
    T["ok"] = True
except BaseException as e:
    T["ok"] = False; T["error"] = str(e); log("ERROR", e)
finally:
    T["total"] = round(time.time() - T["started"], 1)
    json.dump(T, open(f"{OUT}/timing.json", "w"), indent=1)
    log(json.dumps(T))
    shutil.rmtree(PROJ, ignore_errors=True)  # temp cleanup: only out.mp4/timing/log stay
    for f in os.listdir(OUT):
        if f not in ("out.mp4", "timing.json", "render.log", "chunks"):
            p = os.path.join(OUT, f); shutil.rmtree(p, ignore_errors=True) if os.path.isdir(p) else os.remove(p)
