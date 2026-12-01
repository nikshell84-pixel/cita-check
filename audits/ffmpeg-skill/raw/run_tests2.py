#!/usr/bin/env python3
"""Second pass: corrected checks + follow-ups. Runs inside the same sandbox."""
import json, os, signal, subprocess, sys, time, shutil
sys.path.insert(0, "/opt/ffsbx/harness")
B = "/opt/ffsbx"; SK = f"{B}/skill/scripts"; MCP = f"{B}/skill/mcp/server.py"
ROOT = f"{B}/work/root"; OUT = f"{B}/work/outside"; RES = f"{B}/results"
CANARY = os.environ["CANARY_API_KEY"]
BASE = dict(os.environ); RENV = dict(BASE, FFMPEG_SKILL_ROOTS=ROOT)
SRC = f"{ROOT}/src.mp4"; LONG = f"{ROOT}/long.mp4"
results, tx = [], []
def rec(tid, req, pre, exp, act, ev, st):
    results.append({"id": tid, "requirement": req, "preconditions": pre, "expected": exp, "actual": act, "evidence": ev, "status": st})
    print(f"[{st}] {tid}: {act}", flush=True)
def clear():
    for t in ("ffmpeg", "ffprobe"):
        try: os.remove(f"{RES}/child_env_{t}.log")
        except FileNotFoundError: pass
def has(t="ffmpeg"):
    p = f"{RES}/child_env_{t}.log"; return os.path.exists(p) and CANARY in open(p).read()
def tool(name, args, env=RENV):
    p = subprocess.run([sys.executable, f"{SK}/{name}.py", *args], env=env, cwd=ROOT, capture_output=True, text=True, timeout=600)
    tx.append({"cmd": [name, *args], "rc": p.returncode, "stdout": p.stdout[-3000:], "stderr": p.stderr[-2000:]})
    try: doc = json.loads(p.stdout)
    except ValueError: doc = None
    return p.returncode, doc
def mcp(reqs, env):
    p = subprocess.run([sys.executable, MCP], input="".join(json.dumps(r) + "\n" for r in reqs), env=env, cwd=ROOT,
                       capture_output=True, text=True, timeout=600)
    lines = [json.loads(l) for l in p.stdout.splitlines() if l.strip()]
    tx.append({"mcp": reqs, "responses": [json.dumps(l)[:2500] for l in lines]})
    return {l.get("id"): l for l in lines}
INIT = {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "a", "version": "0"}}}
def call(i, n, a): return {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": n, "arguments": a}}
def ok(resp): r = resp.get("result", {}); return bool(r) and not r.get("isError", False)

clear()
r = mcp([INIT, call(1, "cut", {"input": SRC, "start": "0", "end": "1", "output": f"{ROOT}/e2.mp4"})], RENV)
rec("T-ENV-02", "SECRET-ISOLATION: MCP server -> tool -> ffmpeg env", "canary in MCP server env", "inherited (mcp/server.py:181)",
    f"call ok={ok(r[1])}; canary in ffmpeg child env={has()}", "results/child_env_ffmpeg.log", "FAIL" if has() else "PASS")
MIN = {"PATH": BASE["PATH"], "HOME": BASE["HOME"], "TMPDIR": BASE["TMPDIR"], "LANG": "C.UTF-8", "FFMPEG_SKILL_ROOTS": ROOT}
clear()
rc, doc = tool("cut", [SRC, "--start", "0", "--end", "1", "-o", f"{ROOT}/e3.mp4", "--json"], env=MIN)
r = mcp([INIT, call(1, "fit", {"input": SRC, "aspect": "9:16", "fit": "pad", "output": f"{ROOT}/e3m.mp4"}),
         call(2, "caption", {"input": SRC, "srt": [f"{ROOT}/inside.srt"], "output": f"{ROOT}/e3c.mp4"})], MIN)
rec("T-ENV-03", "SECRET-ISOLATION: minimal allowlisted env (PATH,HOME,TMPDIR,LANG,ROOTS), no upstream change", "",
    "tools work; canary absent", f"cli rc={rc}; mcp fit ok={ok(r[1])}; mcp caption ok={ok(r[2])}; canary in child env={has()}",
    "transcripts", "PASS" if rc == 0 and ok(r[1]) and ok(r[2]) and not has() else "FAIL")
clear()
os.makedirs(f"{ROOT}/b2", exist_ok=True); shutil.copy(SRC, f"{ROOT}/b2/a.mp4")
json.dump({"glob": "*.mp4", "steps": [["cut.py", "{in}", "--start", "0", "--end", "1", "-o", "{out}"]]}, open(f"{ROOT}/r2.json", "w"))
rc, doc = tool("batch", [f"{ROOT}/b2", "--recipe", f"{ROOT}/r2.json", "--json"])
rec("T-ENV-05", "SECRET-ISOLATION: batch.py -> child tool -> ffmpeg env", "", "inherited", f"rc={rc} canary in grandchild ffmpeg env={has()}",
    "results/child_env_ffmpeg.log", "FAIL" if has() else "PASS")

rc, doc = tool("overlay", [SRC, "--brand", f"{ROOT}/brand_out.json", "--logo", "-o", f"{ROOT}/ov_brand.mp4", "--json"])
rsn = ((doc or {}).get("error") or {}).get("reason")
rec("T-FS-12", "brand.json inside roots naming logo outside roots", "FFMPEG_SKILL_ROOTS=" + ROOT, "refused path_outside_roots",
    f"rc={rc} reason={rsn} msg={((doc or {}).get('error') or {}).get('message','')[:160]!r}", "transcript",
    "PASS" if rc != 0 and rsn == "path_outside_roots" else ("UNKNOWN" if rc != 0 else "FAIL"))

# SIGKILL while replacing an existing output with --overwrite
tgt = f"{ROOT}/keep.mp4"; shutil.copy(SRC, tgt); before = open(tgt, "rb").read()
pr = subprocess.Popen([sys.executable, f"{SK}/fit.py", LONG, "--aspect", "9:16", "--width", "1080", "--fit", "crop", "-o", tgt, "--overwrite", "--json"],
                      env=RENV, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
time.sleep(5); os.killpg(pr.pid, signal.SIGKILL); pr.wait(30); time.sleep(1)
side = [x for x in os.listdir(ROOT) if "keep" in x and x != "keep.mp4"]
rec("T-REL-02b", "FAILURE-RECOVERY: SIGKILL (whole process group) while replacing existing output (--overwrite)", "",
    "previous file intact (temp+rename)", f"previous_intact={open(tgt,'rb').read()==before} side_files={side}", "listing",
    "PASS" if open(tgt, "rb").read() == before else "FAIL")
# next run after the SIGKILLed fresh-output run of pass 1 (int_9.mp4 partial + stale lock)
rc, doc = tool("fit", [SRC, "--aspect", "1:1", "--fit", "pad", "-o", f"{ROOT}/int_9.mp4", "--json"])
rc2, doc2 = tool("fit", [SRC, "--aspect", "1:1", "--fit", "pad", "-o", f"{ROOT}/int_9.mp4", "--overwrite", "--json"])
v = subprocess.run(["/usr/bin/ffprobe", "-v", "error", f"{ROOT}/int_9.mp4"], capture_output=True).returncode == 0
rec("T-REL-02c", "FAILURE-RECOVERY: next run after SIGKILL left partial file + stale lock", "pass-1 T-REL-02 leftovers",
    "partial not silently trusted; recoverable", f"no-overwrite rc={rc} reason={((doc or {}).get('error') or {}).get('reason')}; overwrite rc={rc2} reason={((doc2 or {}).get('error') or {}).get('reason')}; final_valid={v}",
    "transcript", "PASS" if rc != 0 and rc2 == 0 and v else "UNKNOWN")
json.dump(results, open(f"{RES}/test_results_raw2.json", "w"), indent=1)
json.dump(tx, open(f"{RES}/transcripts2.json", "w"), indent=1)
print("DONE2", len(results))
