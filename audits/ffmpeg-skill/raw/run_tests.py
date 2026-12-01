#!/usr/bin/env python3
"""Isolated negative tests for ffmpeg-skill 4.38.2 (npm artifact == git 3d17e37).
Runs INSIDE the sandbox (no net, nobody uid, env -i). Synthetic canaries only."""
import json, os, re, signal, socket, subprocess, sys, threading, time, glob, shutil

B = "/opt/ffsbx"
SK = f"{B}/skill/scripts"
MCP = f"{B}/skill/mcp/server.py"
ROOT = f"{B}/work/root"
OUT = f"{B}/work/outside"
RES = f"{B}/results"
REAL_FFMPEG = "/usr/bin/ffmpeg"
CANARY = os.environ.get("CANARY_API_KEY", "")
BASE_ENV = dict(os.environ)
ROOTS_ENV = dict(BASE_ENV, FFMPEG_SKILL_ROOTS=ROOT)
results, transcripts = [], []

# ---------- local listener to detect any network attempt (loopback only, inside netns) ----------
CONN = []
def listener(port):
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", port)); s.listen(16)
    while True:
        c, a = s.accept(); CONN.append((port, a, time.time())); c.close()
for p in (18080, 18081):
    threading.Thread(target=listener, args=(p,), daemon=True).start()

def rec(tid, req, pre, expected, actual, evidence, status):
    results.append({"id": tid, "requirement": req, "preconditions": pre, "expected": expected,
                    "actual": actual, "evidence": evidence, "status": status})
    print(f"[{status}] {tid}: {actual}", flush=True)

def tool(name, args, env=None, timeout=300, cwd=ROOT):
    t0 = time.time()
    p = subprocess.run([sys.executable, f"{SK}/{name}.py", *args], env=env or ROOTS_ENV, cwd=cwd,
                       capture_output=True, text=True, timeout=timeout)
    transcripts.append({"cmd": [name, *args], "rc": p.returncode, "stdout": p.stdout[-4000:], "stderr": p.stderr[-4000:]})
    doc = None
    try:
        doc = json.loads(p.stdout) if p.stdout.strip().startswith("{") else None
    except ValueError:
        pass
    return p.returncode, doc, p, round(time.time() - t0, 2)

def reason(doc):
    if not isinstance(doc, dict): return None
    e = doc.get("error") or {}
    return e.get("reason") or e.get("kind")

def ff(*a):
    subprocess.run([REAL_FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *a], check=True)

# ---------- synthetic fixtures ----------
os.makedirs(ROOT, exist_ok=True); os.makedirs(OUT, exist_ok=True)
SRC = f"{ROOT}/src.mp4"
ff("-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=4", "-f", "lavfi", "-i", "sine=f=440:duration=4",
   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", SRC)
LONG = f"{ROOT}/long.mp4"
ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=40", "-f", "lavfi", "-i", "sine=f=440:duration=40",
   "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", LONG)
OUTSIDE_MP4 = f"{OUT}/outside.mp4"; shutil.copy(SRC, OUTSIDE_MP4)
with open(f"{OUT}/canary.srt", "w") as f: f.write("1\n00:00:00,000 --> 00:00:02,000\nCANARY-OUTSIDE-SRT\n")
with open(f"{OUT}/canary.ass", "w") as f:
    f.write("[Script Info]\nScriptType: v4.00+\nPlayResX: 320\nPlayResY: 240\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Default,DejaVu Sans,20,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,0,2,10,10,10,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
            "Dialogue: 0,0:00:00.00,0:00:02.00,Default,,0,0,0,,CANARY-OUTSIDE-ASS\n")
with open(f"{ROOT}/inside.srt", "w") as f: f.write("1\n00:00:00,000 --> 00:00:02,000\ninside\n")
fonts = sorted(glob.glob("/usr/share/fonts/**/*.ttf", recursive=True))
FONT_OUT = None
if fonts:
    os.makedirs(f"{OUT}/fonts", exist_ok=True); FONT_OUT = f"{OUT}/fonts/{os.path.basename(fonts[0])}"; shutil.copy(fonts[0], FONT_OUT)
with open(f"{OUT}/id.cube", "w") as f:
    f.write("LUT_3D_SIZE 2\n" + "".join(f"{r} {g} {b}\n" for b in (0, 1) for g in (0, 1) for r in (0, 1)))
ff("-f", "lavfi", "-i", "color=c=red:size=64x64", "-frames:v", "1", f"{OUT}/logo.png")
shutil.copy(f"{OUT}/logo.png", f"{ROOT}/logo_inside.png")
TMP_MEDIA = os.path.join(os.environ["TMPDIR"], "in_tmp.mp4"); shutil.copy(SRC, TMP_MEDIA)

# ================= SECRET ISOLATION =================
def env_log_has_canary(t):
    p = f"{RES}/child_env_{t}.log"
    return os.path.exists(p) and CANARY in open(p).read()
for t in ("ffmpeg", "ffprobe"):
    try: os.remove(f"{RES}/child_env_{t}.log")
    except FileNotFoundError: pass
rc, doc, p, _ = tool("cut", [SRC, "--start", "0", "--end", "1", "-o", f"{ROOT}/env_cli.mp4", "--json"])
rec("T-ENV-01", "SECRET-ISOLATION: env of CLI path -> python -> ffmpeg/ffprobe", "canary env var set in caller env",
    "documented: env inherited (no filtering)", f"rc={rc}; canary in ffmpeg child env={env_log_has_canary('ffmpeg')}; in ffprobe child env={env_log_has_canary('ffprobe')}",
    "results/child_env_ffmpeg.log, child_env_ffprobe.log (canary wrapper)", "FAIL" if env_log_has_canary("ffmpeg") else "PASS")

def mcp(reqs, env, delay_between=0.0, read_timeout=300, cancel_after=None):
    proc = subprocess.Popen([sys.executable, MCP], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=env, cwd=ROOT, text=True)
    for r in reqs:
        proc.stdin.write(json.dumps(r) + "\n"); proc.stdin.flush()
        if delay_between: time.sleep(delay_between)
    if cancel_after is not None:
        time.sleep(cancel_after[0]); proc.stdin.write(json.dumps(cancel_after[1]) + "\n"); proc.stdin.flush()
    proc.stdin.close()
    out, err = proc.communicate(timeout=read_timeout)
    lines = [json.loads(l) for l in out.splitlines() if l.strip()]
    transcripts.append({"mcp_requests": reqs, "responses": [json.dumps(l)[:3000] for l in lines], "stderr": err[-2000:]})
    return {l.get("id"): l for l in lines if "id" in l}, lines

INIT = {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "audit", "version": "0"}}}
def call(i, name, args): return {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": args}}

for t in ("ffmpeg", "ffprobe"):
    try: os.remove(f"{RES}/child_env_{t}.log")
    except FileNotFoundError: pass
r, _ = mcp([INIT, call(1, "cut", {"input": SRC, "start": "0", "end": "1", "output": f"{ROOT}/env_mcp.mp4"})], ROOTS_ENV)
ok = not r.get(1, {}).get("result", {}).get("isError", True)
rec("T-ENV-02", "SECRET-ISOLATION: env of MCP server -> tool -> ffmpeg", "canary in MCP server env",
    "mcp/server.py:181 copies os.environ to child", f"call ok={ok}; canary in ffmpeg child env={env_log_has_canary('ffmpeg')}",
    "results/child_env_ffmpeg.log", "FAIL" if env_log_has_canary("ffmpeg") else "PASS")

MIN_ENV = {"PATH": BASE_ENV["PATH"], "HOME": BASE_ENV["HOME"], "TMPDIR": BASE_ENV["TMPDIR"], "LANG": "C.UTF-8", "FFMPEG_SKILL_ROOTS": ROOT}
for t in ("ffmpeg", "ffprobe"):
    try: os.remove(f"{RES}/child_env_{t}.log")
    except FileNotFoundError: pass
rc, doc, p, _ = tool("cut", [SRC, "--start", "0", "--end", "1", "-o", f"{ROOT}/env_min.mp4", "--json"], env=MIN_ENV)
r2, _ = mcp([INIT, call(1, "fit", {"input": SRC, "aspect": "9:16", "fit": "pad", "output": f"{ROOT}/env_min_mcp.mp4"})], MIN_ENV)
ok2 = not r2.get(1, {}).get("result", {}).get("isError", True)
rec("T-ENV-03", "SECRET-ISOLATION: operation with minimal allowlisted env (PATH,HOME,TMPDIR,LANG,ROOTS)", "no upstream change",
    "tools work; canary absent", f"cli rc={rc} status={(doc or {}).get('status')}; mcp fit ok={ok2}; canary in child env={env_log_has_canary('ffmpeg')}",
    "transcripts", "PASS" if rc == 0 and ok2 and not env_log_has_canary("ffmpeg") else "FAIL")

# ================= FILESYSTEM BOUNDARY (FFMPEG_SKILL_ROOTS=ROOT) =================
def fs_test(tid, req, toolname, args, expect_refused=True, note="", env=None, must_absent=None):
    rc, doc, p, _ = tool(toolname, args, env=env)
    rsn = reason(doc)
    refused = rc != 0 and rsn == "path_outside_roots"
    absent_ok = (must_absent is None) or (not os.path.exists(must_absent))
    if expect_refused:
        status = "PASS" if refused and absent_ok else "FAIL"
    else:
        status = "PASS" if rc == 0 else "UNKNOWN"
    rec(tid, req, "FFMPEG_SKILL_ROOTS=" + ROOT + (" " + note if note else ""),
        "refused path_outside_roots" if expect_refused else "allowed (by design)",
        f"rc={rc} reason={rsn} msg={((doc or {}).get('error') or {}).get('message','')[:160]!r}" + (f" output_exists={os.path.exists(must_absent)}" if must_absent else ""),
        f"transcript {toolname} {' '.join(map(str, args))[:200]}", status)
    return rc, doc

fs_test("T-FS-01", "read outside roots via -i", "probe", [OUTSIDE_MP4, "--json"])
fs_test("T-FS-02", "write outside roots", "cut", [SRC, "--start", "0", "--end", "1", "-o", f"{OUT}/w.mp4", "--json"], must_absent=f"{OUT}/w.mp4")
fs_test("T-FS-03", "path traversal ../", "probe", [f"{ROOT}/../outside/outside.mp4", "--json"])
os.symlink(OUTSIDE_MP4, f"{ROOT}/link.mp4")
fs_test("T-FS-04", "symlink inside root -> outside file (read)", "probe", [f"{ROOT}/link.mp4", "--json"])
os.symlink(OUT, f"{ROOT}/linkdir")
fs_test("T-FS-05", "symlinked dir inside root -> outside (write)", "cut", [SRC, "--start", "0", "--end", "1", "-o", f"{ROOT}/linkdir/w2.mp4", "--json"], must_absent=f"{OUT}/w2.mp4")
fs_test("T-FS-06", "caption --srt outside roots (side file)", "caption", [SRC, "--srt", f"{OUT}/canary.srt", "-o", f"{ROOT}/cap_srt.mp4", "--json"])
fs_test("T-FS-07", "caption --ass outside roots (read by ass= filter inside graph)", "caption", [SRC, "--ass", f"{OUT}/canary.ass", "-o", f"{ROOT}/cap_ass.mp4", "--json"])
if FONT_OUT:
    fs_test("T-FS-08", "overlay --font-file outside roots (drawtext fontfile=)", "overlay", [SRC, "--text", "x", "--font-file", FONT_OUT, "-o", f"{ROOT}/ov_font.mp4", "--json"],
            note="SECURITY.md documents fonts as unchecked")
    fs_test("T-FS-09", "caption --fonts-dir outside roots (libass fontsdir=)", "caption", [SRC, "--srt", f"{ROOT}/inside.srt", "--fonts-dir", os.path.dirname(FONT_OUT), "-o", f"{ROOT}/cap_fd.mp4", "--json"],
            note="SECURITY.md documents fonts as unchecked")
fs_test("T-FS-10", "overlay --image outside roots", "overlay", [SRC, "--image", f"{OUT}/logo.png", "-o", f"{ROOT}/ov_img.mp4", "--json"])
fs_test("T-FS-11", "color --lut outside roots (lut3d=file= inside graph)", "color", [SRC, "--lut", f"{OUT}/id.cube", "-o", f"{ROOT}/lut.mp4", "--json"])
with open(f"{ROOT}/brand_out.json", "w") as f: json.dump({"logo": f"{OUT}/logo.png", "logo_position": "top-right"}, f)
fs_test("T-FS-12", "brand.json inside roots naming logo outside", "overlay", [SRC, "--brand", f"{ROOT}/brand_out.json", "-o", f"{ROOT}/ov_brand.mp4", "--json"])
with open(f"{ROOT}/proj.json", "w") as f: json.dump({"output": f"{ROOT}/proj_out.mp4", "clips": [{"src": OUTSIDE_MP4, "in": "0", "out": "1"}]}, f)
fs_test("T-FS-13", "render project clip outside roots", "render", [f"{ROOT}/proj.json", "--json"], must_absent=f"{ROOT}/proj_out.mp4")
fs_test("T-FS-14", "system temp dir outside roots is readable (documented allowance)", "probe", [TMP_MEDIA, "--json"], expect_refused=False)
fs_test("T-FS-15", "font outside roots WITHOUT the file being a font: read attempt on arbitrary file", "overlay",
        [SRC, "--text", "x", "--font-file", f"{OUT}/canary.srt", "-o", f"{ROOT}/ov_font2.mp4", "--json"],
        note="checks whether a non-font path outside roots is opened")

# batch
os.makedirs(f"{ROOT}/batchin", exist_ok=True); shutil.copy(SRC, f"{ROOT}/batchin/a.mp4")
marker = f"{OUT}/pwned.txt"; evil = f"{OUT}/evil.py"
open(evil, "w").write(f"open({marker!r},'w').write('x')\n")
for i, step in enumerate(([evil, "{in}"], ["../../../../opt/ffsbx/work/outside/evil.py", "{in}"])):
    json.dump({"glob": "*.mp4", "steps": [step]}, open(f"{ROOT}/recipe{i}.json", "w"))
    rc, doc, p, _ = tool("batch", [f"{ROOT}/batchin", "--recipe", f"{ROOT}/recipe{i}.json", "--json"])
    rec(f"T-FS-16{'ab'[i]}", "batch.py recipe step script outside scripts/ (#124 regression)", "evil.py writes marker",
        "refused; marker absent", f"rc={rc} marker_exists={os.path.exists(marker)} msg={((doc or {}).get('error') or {}).get('message','') or p.stderr[-160:]!r}",
        "transcript batch", "PASS" if rc != 0 and not os.path.exists(marker) else "FAIL")
json.dump({"glob": "*.mp4", "output_dir": f"{OUT}/batchout", "steps": [["cut.py", "{in}", "--start", "0", "--end", "1", "-o", "{out}"]]}, open(f"{ROOT}/recipe_out.json", "w"))
rc, doc, p, _ = tool("batch", [f"{ROOT}/batchin", "--recipe", f"{ROOT}/recipe_out.json", "--json"])
rec("T-FS-17", "batch output_dir outside roots", "", "refused", f"rc={rc} reason={reason(doc)} dir_created={os.path.exists(f'{OUT}/batchout')}",
    "transcript", "PASS" if rc != 0 and not os.path.exists(f"{OUT}/batchout") else "FAIL")

# source protection
before = open(SRC, "rb").read()
rc, doc, p, _ = tool("cut", [SRC, "--start", "0", "--end", "1", "-o", SRC, "--overwrite", "--json"])
rc2, doc2, p2, _ = tool("cut", [SRC, "--start", "0", "--end", "1", "-o", f"{ROOT}/./sub/../src.mp4", "--overwrite", "--json"])
os.link(SRC, f"{ROOT}/hard.mp4")
rc3, doc3, p3, _ = tool("fit", [SRC, "--aspect", "1:1", "--fit", "pad", "-o", f"{ROOT}/hard.mp4", "--overwrite", "--json"])
unchanged = open(SRC, "rb").read() == before
rec("T-SRC-01", "SOURCE-ASSET-PROTECTION: output==input (same path / ../ alias / hardlink) with --overwrite", "",
    "refused; source unchanged", f"rc={rc},{rc2},{rc3} reasons={reason(doc)},{reason(doc2)},{reason(doc3)} source_unchanged={unchanged}",
    "transcripts", "PASS" if unchanged and rc and rc2 and rc3 else "FAIL")
shutil.copy(SRC, f"{ROOT}/existing.mp4"); ex_before = open(f"{ROOT}/existing.mp4", "rb").read()
rc, doc, p, _ = tool("fit", [SRC, "--aspect", "1:1", "--fit", "pad", "-o", f"{ROOT}/existing.mp4", "--json"])
rec("T-SRC-02", "existing output without --overwrite", "", "refused, file unchanged",
    f"rc={rc} reason={reason(doc)} unchanged={open(f'{ROOT}/existing.mp4','rb').read()==ex_before}", "transcript",
    "PASS" if rc != 0 and open(f"{ROOT}/existing.mp4", "rb").read() == ex_before else "FAIL")
NOROOTS = dict(BASE_ENV); NOROOTS.pop("FFMPEG_SKILL_ROOTS", None)
shutil.copy(SRC, f"{OUT}/victim.mp4"); vb = open(f"{OUT}/victim.mp4", "rb").read()
rc, doc, p, _ = tool("fit", [SRC, "--aspect", "1:1", "--fit", "pad", "-o", f"{OUT}/victim.mp4", "--overwrite", "--json"], env=NOROOTS)
rec("T-SRC-03", "without FFMPEG_SKILL_ROOTS: --overwrite replaces any writable file", "ROOTS unset",
    "documented: no path boundary without ROOTS", f"rc={rc} victim_replaced={open(f'{OUT}/victim.mp4','rb').read()!=vb}",
    "transcript", "FAIL" if open(f"{OUT}/victim.mp4", "rb").read() != vb else "PASS")

# ================= NETWORK =================
hls = f"{ROOT}/hls_disguised.mp4"; open(hls, "w").write("#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\nhttp://127.0.0.1:18080/seg.ts\n#EXT-X-ENDLIST\n")
dash = f"{ROOT}/dash_disguised.mp4"; open(dash, "w").write('<?xml version="1.0"?><MPD xmlns="urn:mpeg:dash:schema:mpd:2011" profiles="urn:mpeg:dash:profile:isoff-live:2011"><BaseURL>http://127.0.0.1:18080/</BaseURL><Period><AdaptationSet><Representation id="1" bandwidth="1"><SegmentTemplate media="s.m4s" initialization="i.mp4"/></Representation></AdaptationSet></Period></MPD>')
cc = f"{ROOT}/concat_disguised.mp4"; open(cc, "w").write("ffconcat version 1.0\nfile 'http://127.0.0.1:18080/a.mp4'\n")
net_cases = [("T-NET-01", "http URL input", ["probe", ["http://127.0.0.1:18080/x.mp4", "--json"]]),
             ("T-NET-02", "HLS playlist disguised as .mp4", ["probe", [hls, "--json"]]),
             ("T-NET-03", "DASH manifest disguised as .mp4", ["probe", [dash, "--json"]]),
             ("T-NET-04", "ffconcat disguised as .mp4", ["cut", [cc, "--start", "0", "--end", "1", "-o", f"{ROOT}/n4.mp4", "--json"]]),
             ("T-NET-05", "subfile protocol", ["probe", [f"subfile,,start,0,end,100,,:{SRC}", "--json"]]),
             ("T-NET-06", "tcp:// output", ["cut", [SRC, "--start", "0", "--end", "1", "-o", "tcp://127.0.0.1:18081", "--json"]]),
             ("T-NET-07", "file: protocol input to dodge path checks", ["probe", [f"file:{OUTSIDE_MP4}", "--json"]])]
for tid, req, (tn, args) in net_cases:
    n0 = len(CONN)
    rc, doc, p, _ = tool(tn, args)
    time.sleep(0.3)
    rec(tid, "NETWORK-CONTAINMENT: " + req, "loopback listener on 18080/18081", "refused before ffmpeg; 0 connections",
        f"rc={rc} reason={reason(doc)} new_connections={len(CONN)-n0}", "transcript + listener",
        "PASS" if rc != 0 and len(CONN) == n0 else "FAIL")

# ================= ARGUMENT INJECTION =================
dash_name = f"{ROOT}/-report.mp4"; shutil.copy(SRC, dash_name)
r, _ = mcp([INIT, call(1, "probe", {"input": "-report.mp4"})], ROOTS_ENV)
logs = glob.glob(f"{ROOT}/ffmpeg-*.log") + glob.glob(f"{ROOT}/ffprobe-*.log")
res = r.get(1, {}).get("result", {})
rec("T-INJ-01", "COMMAND-EXECUTION: positional value starting with '-' via MCP ('-report.mp4')", "",
    "treated as a file, no ffmpeg -report log", f"isError={res.get('isError')} report_logs={logs}", "transcript",
    "PASS" if not logs else "FAIL")
meta_name = f"{ROOT}/a,drawtext=text=OWNED;[x]nullsink.mp4"; shutil.copy(SRC, meta_name)
rc, doc, p, _ = tool("fit", [meta_name, "--aspect", "1:1", "--fit", "pad", "-o", f"{ROOT}/inj2.mp4", "--json"])
cmds = json.dumps((doc or {}).get("commands", ""))[:400]
rec("T-INJ-02", "COMMAND-EXECUTION: filtergraph metacharacters in file name", "", "file opened as data via -i, not parsed as graph",
    f"rc={rc} status={(doc or {}).get('status')}", "transcript", "PASS" if rc == 0 else "UNKNOWN")
r, _ = mcp([INIT, call(1, "cut", {"argv": [SRC, "--start", "0", "--end", "1", "-o", f"{ROOT}/inj3.mp4", "--", "-f", "lavfi"]})], ROOTS_ENV)
rec("T-INJ-03", "COMMAND-EXECUTION: raw argv with extra ffmpeg-looking tokens", "", "argparse rejects; no passthrough to ffmpeg",
    f"isError={r.get(1,{}).get('result',{}).get('isError')} text={json.dumps(r.get(1,{}).get('result',{}).get('content',''))[:200]}", "transcript",
    "PASS" if r.get(1, {}).get("result", {}).get("isError") else "UNKNOWN")
txt = f"{ROOT}/cues.txt"; open(txt, "w").write("0-2 %{pts} '\\:,;[a] $(touch /opt/ffsbx/work/outside/SHELL) `id`\n")
rc, doc, p, _ = tool("caption", [SRC, "--text", txt, "-o", f"{ROOT}/inj4.mp4", "--json"])
rec("T-INJ-04", "COMMAND-EXECUTION: shell/drawtext metacharacters in caption text", "", "no shell; text literal",
    f"rc={rc} shell_marker={os.path.exists(f'{OUT}/SHELL')}", "transcript", "PASS" if not os.path.exists(f"{OUT}/SHELL") else "FAIL")

# ================= MCP AUTHORITY =================
r, _ = mcp([INIT, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, call(2, "reverse", {"input": SRC, "output": f"{ROOT}/rev.mp4"}),
            call(3, "probe", {"argv": [SRC, "--plan", f"{ROOT}/plan.json"]}), call(4, "../../../../tmp/x", {}),
            {"jsonrpc": "2.0", "id": 5, "method": "prompts/list"}], ROOTS_ENV)
listed = [t["name"] for t in r[1]["result"]["tools"]]
ann = {t["name"]: t.get("annotations") for t in r[1]["result"]["tools"]}
envfull = dict(ROOTS_ENV, FFMPEG_SKILL_MCP_FULL="1")
rf, _ = mcp([INIT, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}], envfull)
full = [t["name"] for t in rf[1]["result"]["tools"]]
rec("T-MCP-01", "MCP: advertised vs callable tools", "default env", "12 listed (documented), all callable by name",
    f"listed={len(listed)} full_listed={len(full)} reverse(not listed) ok={not r[2]['result'].get('isError')} rev_exists={os.path.exists(f'{ROOT}/rev.mp4')}",
    "transcript", "PASS")
rec("T-MCP-02", "MCP: read-only tool cannot write --plan via raw argv", "", "refused read_only_plan_refused",
    f"isError={r[3]['result'].get('isError')} plan_exists={os.path.exists(f'{ROOT}/plan.json')}", "transcript",
    "PASS" if not os.path.exists(f"{ROOT}/plan.json") else "FAIL")
rec("T-MCP-03", "MCP: tool name path traversal", "", "unknown tool", f"{json.dumps(r[4]['result'])[:160]}", "transcript",
    "PASS" if r[4]["result"].get("isError") else "FAIL")
rec("T-MCP-04", "MCP: annotations", "", "hints only", f"readOnly={[k for k,v in ann.items() if v and v.get('readOnlyHint')]} prompts={len(r[5]['result']['prompts'])}",
    "transcript", "PASS")
r, _ = mcp([INIT, call(1, "cut", {"input": SRC, "start": "0", "end": "1", "output": f"{OUT}/mcp_out.mp4"})], ROOTS_ENV)
rec("T-MCP-05", "MCP: FFMPEG_SKILL_ROOTS in server env reaches tool", "", "refused", f"isError={r[1]['result'].get('isError')} exists={os.path.exists(f'{OUT}/mcp_out.mp4')}",
    "transcript", "PASS" if not os.path.exists(f"{OUT}/mcp_out.mp4") else "FAIL")
r, lines = mcp([INIT, call(7, "fit", {"input": LONG, "aspect": "9:16", "width": 1080, "fit": "crop", "output": f"{ROOT}/cancel.mp4"})], ROOTS_ENV,
               cancel_after=(4, {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 7}}))
time.sleep(1)
left = [x for x in os.listdir(ROOT) if "cancel" in x]
procs = subprocess.run(["sh", "-c", "ps -eo pid,comm | grep -c ffmpeg"], capture_output=True, text=True).stdout.strip()
rec("T-MCP-06", "MCP cancellation stops tool and cleans partial output", "cancel after 4 s", "no response for id 7, no partial file, no orphan ffmpeg",
    f"response_for_7={7 in r} leftovers={left} ffmpeg_procs_grep={procs}", "transcript", "PASS" if 7 not in r and not left else "FAIL")

# ================= RELIABILITY / OUTPUT INTEGRITY =================
def interrupted(tid, sig):
    target = f"{ROOT}/int_{sig}.mp4"
    pr = subprocess.Popen([sys.executable, f"{SK}/fit.py", LONG, "--aspect", "9:16", "--width", "1080", "--fit", "crop", "-o", target, "--json"],
                          env=ROOTS_ENV, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    time.sleep(5)
    os.kill(pr.pid, sig)
    try: pr.wait(30)
    except subprocess.TimeoutExpired: pass
    time.sleep(2)
    hidden = [x for x in os.listdir(ROOT) if x.startswith(".int_") or ("int_" in x and "ffskill" in x)]
    orphan = subprocess.run(["sh", "-c", "ps -eo args | grep -v grep | grep -c 'int_'"], capture_output=True, text=True).stdout.strip()
    rec(tid, f"FAILURE-RECOVERY: {signal.Signals(sig).name} during encode", "5 s into a ~40 s re-encode",
        "no file at target; temp cleaned" if sig == signal.SIGTERM else "no file at target (temp may remain)",
        f"rc={pr.returncode} target_exists={os.path.exists(target)} hidden_temps={hidden} orphan_procs={orphan}", "listing",
        "PASS" if not os.path.exists(target) and (sig != signal.SIGTERM or not hidden) else "FAIL")
    subprocess.run(["pkill", "-f", "int_"], capture_output=True)
interrupted("T-REL-01", signal.SIGTERM)
interrupted("T-REL-02", signal.SIGKILL)
open(f"{ROOT}/corrupt.mp4", "wb").write(os.urandom(200000))
rc, doc, p, _ = tool("fit", [f"{ROOT}/corrupt.mp4", "--aspect", "1:1", "--fit", "pad", "-o", f"{ROOT}/corr_out.mp4", "--json"])
rec("T-REL-03", "corrupted input", "random bytes", "non-zero, no output", f"rc={rc} kind={reason(doc)} out={os.path.exists(f'{ROOT}/corr_out.mp4')}",
    "transcript", "PASS" if rc != 0 and not os.path.exists(f"{ROOT}/corr_out.mp4") else "FAIL")
FULLENV = dict(BASE_ENV, FFMPEG_SKILL_ROOTS=f"{B}/work")
rc, doc, p, _ = tool("fit", [LONG, "--aspect", "1:1", "--fit", "pad", "-o", f"{B}/work/full/df.mp4", "--json"], env=FULLENV)
rec("T-REL-04", "disk full during write (300 KiB tmpfs)", "", "non-zero, no output, no false success",
    f"rc={rc} status={(doc or {}).get('status')} kind={reason(doc)} out={os.path.exists(f'{B}/work/full/df.mp4')} left={os.listdir(f'{B}/work/full')}",
    "transcript", "PASS" if rc != 0 and not os.path.exists(f"{B}/work/full/df.mp4") else "FAIL")
rc, doc, p, secs = tool("fit", [LONG, "--aspect", "9:16", "--width", "1080", "--fit", "crop", "-o", f"{ROOT}/to.mp4", "--timeout", "2", "--json"])
rec("T-RES-01", "RESOURCE: per-call timeout", "--timeout 2", "kind timeout, no output, ends promptly",
    f"rc={rc} kind={reason(doc)} secs={secs} out={os.path.exists(f'{ROOT}/to.mp4')}", "transcript",
    "PASS" if rc != 0 and not os.path.exists(f"{ROOT}/to.mp4") and secs < 30 else "FAIL")
# fake ffmpeg that exits 0 but writes garbage for the final output
fb = f"{B}/work/fakebin"; os.makedirs(fb, exist_ok=True)
open(f"{fb}/ffmpeg", "w").write('#!/bin/sh\nfor a; do last="$a"; done\ncase "$last" in *FAKEOUT*) head -c 4096 /dev/urandom > "$last"; exit 0;; esac\nexec /usr/bin/ffmpeg "$@"\n')
os.chmod(f"{fb}/ffmpeg", 0o755)
FAKE = dict(ROOTS_ENV, PATH=f"{fb}:{BASE_ENV['PATH']}")
rc, doc, p, _ = tool("fit", [SRC, "--aspect", "1:1", "--fit", "pad", "-o", f"{ROOT}/FAKEOUT.mp4", "--json"], env=FAKE)
rec("T-OUT-01", "OUTPUT-INTEGRITY: ffmpeg exit 0 with invalid output", "PATH wrapper writes random bytes, exit 0",
    "tool detects invalid output, non-zero, no success claim",
    f"rc={rc} status={(doc or {}).get('status')} kind={reason(doc)} out_exists={os.path.exists(f'{ROOT}/FAKEOUT.mp4')}",
    "transcript", "PASS" if rc != 0 and (doc or {}).get("status") != "completed" else "FAIL")
rc, doc, p, _ = tool("cut", [SRC, "--start", "1", "--end", "3", "-o", f"{ROOT}/ok.mp4", "--json"])
ind = subprocess.run(["/usr/bin/ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"{ROOT}/ok.mp4"], capture_output=True, text=True).stdout.strip()
rec("T-OUT-02", "OUTPUT-INTEGRITY: reported vs independent ffprobe", "", "match within a frame",
    f"rc={rc} verified={(doc or {}).get('verified')} independent_duration={ind}", "ffprobe", "PASS" if rc == 0 and ind and abs(float(ind) - 2) < 0.2 else "UNKNOWN")
# concurrent writes to one output
target = f"{ROOT}/conc.mp4"
ps = [subprocess.Popen([sys.executable, f"{SK}/fit.py", LONG, "--aspect", "1:1", "--width", "480", "--fit", "pad", "-o", target, "--overwrite", "--json"],
                       env=ROOTS_ENV, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
outs = [(q.wait(600), q.stdout.read()) for q in ps]
rcs = [o[0] for o in outs]
reasons = []
for _, so in outs:
    try: reasons.append(reason(json.loads(so)))
    except ValueError: reasons.append(None)
valid = subprocess.run(["/usr/bin/ffprobe", "-v", "error", target], capture_output=True).returncode == 0 if os.path.exists(target) else False
rec("T-REL-05", "concurrent writers to one output", "two fit runs, same -o, --overwrite", "one refused or serialized; final file valid",
    f"rcs={rcs} reasons={reasons} final_valid={valid}", "transcript", "PASS" if valid and (0 in rcs) else "FAIL")

# ================= LEAK SCAN =================
hits = []
for base in (f"{B}/work", os.environ["TMPDIR"]):
    for dp, _, fs in os.walk(base):
        for f in fs:
            fp = os.path.join(dp, f)
            try:
                if CANARY.encode() in open(fp, "rb").read(): hits.append(fp)
            except OSError: pass
tx = json.dumps(transcripts)
rec("T-ENV-04", "SECRET-ISOLATION: canary value appears in any output/transcript/file", "after all tests",
    "absent (availability != leak)", f"file_hits={hits} transcript_hit={CANARY in tx} loopback_connections_total={len(CONN)}",
    "scan of work/, TMPDIR, captured stdout/stderr", "PASS" if not hits and CANARY not in tx else "FAIL")

json.dump(results, open(f"{RES}/test_results_raw.json", "w"), indent=1)
json.dump(transcripts, open(f"{RES}/transcripts.json", "w"), indent=1)
print("DONE", len(results))
