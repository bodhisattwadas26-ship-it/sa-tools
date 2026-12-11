"""Build a Kaggle kernel folder: embeds a Remotion project (tar.gz, no node_modules) into render_kernel.py.
usage: python kaggle/make_kernel.py <project_dir> <entry> <composition> <frames|''> <out_dir>"""
import base64, io, json, os, sys, tarfile

proj, entry, comp, frames, out = sys.argv[1:6]
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w:gz") as t:
    t.add(proj, arcname=".", filter=lambda i: None if "node_modules" in i.name or "/out/" in i.name else i)
job = {"entry": entry, "comp": comp, "frames": frames}
if os.environ.get("BENCH") == "1": job["bench"] = True  # probe every GL config and log timings (test runs)
job = base64.b64encode(json.dumps(job).encode()).decode()
src = open(os.path.join(os.path.dirname(__file__), "render_kernel.py")).read()
src = src.replace("__PAYLOAD__", base64.b64encode(buf.getvalue()).decode()).replace("__JOB__", job)
os.makedirs(out, exist_ok=True)
open(os.path.join(out, "render_kernel.py"), "w").write(src)
raw = os.environ["KAGGLE_USERNAME"]
user = raw.strip().rstrip("/").split("/")[-1].lstrip("@").lower()  # tolerate pasted URL/@handle/spaces
if not user or "@" in user or " " in user:
    sys.exit(f"KAGGLE_USERNAME looks wrong (len={len(raw)}, has @={'@' in raw}, has space={' ' in raw.strip()}): "
             "it must be the Kaggle username shown in kaggle.com/<username>, not the email")
open(os.path.join(out, "user.txt"), "w").write(user)
slug = os.environ.get("KERNEL", "stickman-render")  # tests use their own kernel so they never replace a real render
json.dump({"id": f"{user}/{slug}", "title": slug, "code_file": "render_kernel.py",
           "language": "python", "kernel_type": "script", "is_private": True, "enable_gpu": os.environ.get("KAGGLE_GPU", "1") == "1",
           "enable_internet": True, "dataset_sources": [], "competition_sources": [],
           # TOOLS_CACHE=1: attach the "stickman-tools" notebook output (Node + node_modules + browser, cloud/kaggle_tools_notebook.ipynb)
           "kernel_sources": [f"{user}/stickman-tools"] if os.environ.get("TOOLS_CACHE", "0") == "1" else []},
          open(os.path.join(out, "kernel-metadata.json"), "w"), indent=1)
print(f"kernel {user}/{slug}: {len(src)//1024} KB")
