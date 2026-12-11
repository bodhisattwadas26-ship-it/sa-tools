# Runs ON Kaggle (pushed by .github/workflows/kaggle-render.yml via kaggle/make_kernel.py).
# Unpacks the embedded Remotion project, installs Node + deps, renders, and leaves only
# out.mp4 + timing.json + render.log in /kaggle/working (Kaggle's saved output). All work files live in /tmp.
import base64, io, json, os, queue, shutil, subprocess, sys, tarfile, threading, time, urllib.request

PAYLOAD = "__PAYLOAD__"
JOB = json.loads(base64.b64decode("__JOB__"))  # {"entry":..., "comp":..., "frames": "0-59" or ""}
OUT = "/kaggle/working"
PROJ = "/tmp/proj"
NODE_VER = "v22.12.0"
LOG = open(f"{OUT}/render.log", "w")
T = {"started": time.time(), "cpus": os.cpu_count()}
GPUS = int(subprocess.run("nvidia-smi -L 2>/dev/null | grep -c GPU", shell=True, capture_output=True, text=True).stdout.strip() or 0)
T["gpus"] = GPUS
LOCK = threading.Lock()

def log(*a):
    s = " ".join(str(x) for x in a)
    with LOCK: print(s, flush=True); LOG.write(s + "\n"); LOG.flush()

def sh(cmd, check=True, env=None, **kw):
    log("$", cmd)
    # stream output line by line so the Kaggle log shows live progress ("Rendered 400/1722")
    p = subprocess.Popen(cmd, shell=True, cwd=kw.get("cwd", PROJ), env=env or ENV, text=True,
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
    if GPUS:  # Chrome for Testing (not headless shell) is what can reach the GPU; vulkan needs the loader + NVIDIA ICD
        sh("(apt-get install -y -qq libvulkan1 >/dev/null 2>&1 || (apt-get update -qq && apt-get install -y -qq libvulkan1 >/dev/null 2>&1)); "
           "ls /usr/share/vulkan/icd.d /etc/vulkan/icd.d 2>/dev/null; nvidia-smi -L", check=False)
        sh(f"npx remotion gpu --chrome-mode=chrome-for-testing --gl=angle-egl 2>&1 | grep -iE 'webgl|vulkan|opengl|raster' || true", check=False)

def bundle():
    # bundle once (webpack) and render every chunk/probe from it, instead of re-bundling per remotion call
    sh(f"npx remotion bundle {JOB['entry']} --out-dir /tmp/bundle")
    JOB["src"] = "/tmp/bundle"

class GpuWatch:
    # samples per-GPU utilisation + memory while a block runs: the only reliable "is the GPU really used" signal
    # (chrome://gpu says "WebGL: Hardware accelerated" even for SwiftShader)
    def __enter__(self):
        self.p = subprocess.Popen("nvidia-smi --query-gpu=index,utilization.gpu,memory.used --format=csv,noheader,nounits -lms 2000",
                                  shell=True, stdout=subprocess.PIPE, text=True) if GPUS else None
        return self
    def __exit__(self, *a):
        self.use = {}
        if not self.p: return
        self.p.terminate(); out = self.p.communicate()[0]
        for line in out.splitlines():
            try: i, u, m = (int(x) for x in line.split(","))
            except ValueError: continue
            d = self.use.setdefault(i, [0, 0, 0]); d[0] += u; d[1] += 1; d[2] = max(d[2], m)
        self.use = {i: {"util_avg": round(d[0] / d[1]), "mem_max_mb": d[2]} for i, d in self.use.items()}
        log("gpu use:", self.use)
    def busy(self):  # some GPU did real work
        return any(v["util_avg"] >= 5 and v["mem_max_mb"] >= 150 for v in self.use.values())

# (chrome mode, gl): GPU options first. User rule 2026-12-11: GPU T4 x2 is the main path, CPU (swangle) only as fallback.
GPU_CFGS = [("chrome-for-testing", "angle-egl"), ("chrome-for-testing", "vulkan"), ("chrome-for-testing", "egl"), ("headless-shell", "angle-egl")]
CPU_CFG = ("headless-shell", "swangle")
CONC = {"gpu": JOB.get("concurrency") or 2, "cpu": 1}  # concurrency per browser; CPU keeps the old rule (1, no WebGL tab flicker)

def render(cfg, frames, out, env=None):
    f = f"--frames={frames}" if frames else ""
    c = CONC["cpu" if cfg == CPU_CFG else "gpu"]
    return sh(f"npx remotion render {JOB.get('src', JOB['entry'])} {JOB['comp']} {out} {f} --chrome-mode={cfg[0]} --gl={cfg[1]} "
              f"--image-format=jpeg --jpeg-quality=90 --concurrency={c} --timeout=600000 --log=info", check=False, env=env)

GL = {"cfg": None}
def probe():
    # GPU session: take the first GPU config that renders AND really loads a GPU (bench=1: time them all, keep the fastest).
    # No GPU / nothing worked on the GPU: software GL (swangle), the old CPU path.
    best = None
    for cfg in (GPU_CFGS if GPUS else []) + [CPU_CFG]:
        if best and not JOB.get("bench"): break
        name = f"probe_{cfg[0].split('-')[0]}_{cfg[1]}"
        with GpuWatch() as w:
            t = time.time(); rc = render(cfg, "0-29", "/tmp/probe.mp4"); dt = round(time.time() - t, 1)
        ok = rc == 0 and (cfg == CPU_CFG or w.busy())
        T[name] = {"s": dt if rc == 0 else f"fail rc={rc}", "gpu": w.use, "gpu_used": w.busy()}
        if ok and (best is None or dt < best[1]): best = (cfg, dt)
    if not best: raise SystemExit("no GL backend worked")
    GL["cfg"] = best[0]; T["gl"] = "/".join(best[0])
    # proof line for the run log / render-collect summary (grep GPU_PROOF)
    log("GPU_PROOF", json.dumps({"gpus": GPUS, "cfg": T["gl"], "probe": T[f"probe_{best[0][0].split('-')[0]}_{best[0][1]}"]}))

CHUNK = 300
def total_frames():
    # ask Remotion for the composition length (last line of `compositions` output holds "<id> <fps> <WxH> <frames> (..)")
    p = subprocess.run(f"npx remotion compositions {JOB.get('src', JOB['entry'])} --gl=swangle", shell=True, cwd=PROJ,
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
    parts = [(s0, min(s0 + CHUNK - 1, b), f"{OUT}/chunks/c{s0:05d}.mp4") for s0 in range(a, b + 1, CHUNK)]
    # one render process (own Chrome) per GPU, each pulling the next chunk; CPU path = 1 worker as before.
    # CUDA_VISIBLE_DEVICES/NVIDIA_VISIBLE_DEVICES ask each Chrome for its own GPU; GpuWatch logs whether both T4s got load.
    workers = JOB.get("workers") or (GPUS if GPUS and GL["cfg"] != CPU_CFG else 1)
    T["workers"] = workers
    q, errs = queue.Queue(), []
    for x in parts: q.put(x)
    def work(i):
        env = dict(ENV, CUDA_VISIBLE_DEVICES=str(i % max(GPUS, 1)), NVIDIA_VISIBLE_DEVICES=str(i % max(GPUS, 1)))
        while not errs:
            try: s0, s1, f = q.get_nowait()
            except queue.Empty: return
            t = time.time()
            if render(GL["cfg"], f"{s0}-{s1}", f, env=env):
                errs.append(f"render failed in frames {s0}-{s1} (finished chunks kept in chunks/)"); return
            log(f"== chunk {s0}-{s1} of {a}-{b} (worker {i}): {round(time.time()-t)} s")
    with GpuWatch() as w:
        th = [threading.Thread(target=work, args=(i,)) for i in range(workers)]
        for x in th: x.start()
        for x in th: x.join()
    T["render_gpu"] = w.use
    log("GPU_PROOF render", json.dumps({"cfg": T["gl"], "workers": workers, "per_gpu": w.use}))
    if errs: raise SystemExit(errs[0])
    parts = [f for _, _, f in parts]
    open("/tmp/list.txt", "w").write("".join(f"file '{x}'\n" for x in parts))
    sh(f"npx remotion ffmpeg -y -f concat -safe 0 -i /tmp/list.txt -c copy {OUT}/out.mp4")
    shutil.rmtree(f"{OUT}/chunks")

try:
    step("node", node); step("deps", deps); step("bundle", bundle); step("probe", probe); step("render", full)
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
