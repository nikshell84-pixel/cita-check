# EVIDENCE — ffmpeg-skill security audit

Target: `kajisho5/ffmpeg-skill` v4.38.2, commit `3d17e37df66c6d4ecc12ec03a93d56b55c83d828`.
Audit date: 2026-12-01. Raw data: `raw/`.

Labels: **[факт]** is observed or reproduced. **[умозаключение]** is inferred from code. **[непроверено]** is not checked in this audit.

## 1. Acquisition and baseline

| Item | Value | Source |
|---|---|---|
| Clone | `git clone --no-checkout` with `core.hooksPath=/dev/null` into `/home/user/kajisho5/ffmpeg-skill`, full history (1098 commits, 308 tags) | git via session proxy, anonymous read |
| HEAD | `3d17e37df66c6d4ecc12ec03a93d56b55c83d828`, 2026-12-01 09:15:15 UTC, `github-actions[bot]`, "chore(release): bump version to 4.38.2" | `git log -1` |
| Latest tag | `v4.38.2` (the intake's "v4.38.2" is confirmed current at audit time) | `git tag --sort=-creatordate` |
| npm `latest` | `4.38.2`, published 2026-12-01T09:20:48Z by `kajisho5` | registry.npmjs.org metadata |
| License | MIT | `LICENSE`, package.json |
| Runtime | Python ≥3.10 (3.10 deprecated), FFmpeg ≥6.1, Node ≥16 only for the npx installer; Python stdlib only, zero npm dependencies | package.json, bin/install.js:91-99 |
| Entry points | `bin/install.js` (install/uninstall/setup/contract/doctor/mcp/review); 41 `scripts/*.py` tools + `_contract.py`, `_review.py`; `mcp/server.py` (stdio JSON-RPC, protocol 2024-11-05) | code |
| Lockfiles | none needed (no dependencies); `package-lock.json` git-ignored | .gitignore |

## 2. Supply chain

Commands (artifact downloaded, never executed):

```
curl https://registry.npmjs.org/ffmpeg-skill > meta.json
curl -o pkg.tgz https://registry.npmjs.org/ffmpeg-skill/-/ffmpeg-skill-4.38.2.tgz
openssl dgst -sha512 -binary pkg.tgz | base64        # == dist.integrity
npm install --ignore-scripts ffmpeg-skill@4.38.2 && npm audit signatures   # in an empty temp project
```

- **Artifact integrity [факт]:**
  - sha512 `AtpsCTfm…JAhjA==` matches `dist.integrity`.
  - sha1 `41fcec99933e906d1163267f7a9ab5efb3b9abf2` matches `dist.shasum`.
  - `npm audit signatures`: "1 package has a verified registry signature; 1 package has a verified attestation".
- **Provenance [факт]:**
  - SLSA v1 subject digest equals the tarball sha512.
  - Builder: GitHub-hosted runner. Workflow: `kajisho5/ffmpeg-skill/.github/workflows/release.yml@refs/heads/main`.
  - Resolved source commit: `bd4d3c31e1a6a66f2a57145507a841623dbdcea1`. This is the parent of `3d17e37`; the release job commits the version bump.
  - Registry `gitHead`: `3d17e37…`.
- **Content equality [факт]:** all 95 files in the tarball are byte-identical to `3d17e37`. No extra files; no PE/ELF/Mach-O/ZIP magic.
- **Lifecycle scripts [факт]:** none (`preinstall`/`install`/`postinstall` absent). `npx ffmpeg-skill` only copies files (`bin/install.js:368-428`). `setup` additionally runs `winget install --id Gyan.FFmpeg -e`, `brew` or `apt-get` (`bin/install.js:195-245`).
- **Plugin channel [факт]:**
  - `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json` point to `git-subdir` of branch `plugin`, a mutable ref with no attestation.
  - Branch head: `2449c01c9676bbdb6b922ffbf3c156d9c8fd59be`, "plugin: ffmpeg-skill 4.38.2 (built from 3d17e37)".
  - 99 files. Equal to main except `README.md` (shortened), `package.json` (bin/scripts removed) and `.claude-plugin/icon.png` (same sha256 as `.codex-plugin/icon.png`).
  - No hooks, no `.mcp.json`, no executables.
- **Distinctions:**
  - Integrity: the bytes are what npm serves.
  - Origin: the package was built by this repo's workflow.
  - Neither says the content is safe. Content safety is sections 3–8 and applies to this version only.
- **CI [факт]:**
  - All `uses:` pinned to 40-char SHAs.
  - Top-level `permissions: contents: read`.
  - `release.yml` job has `contents: write`, `id-token: write`, `actions: write`.
  - `dependabot-auto-merge.yml` (`pull_request_target`, actor-gated) auto-merges minor/patch bumps for github-actions and npm.
  - Every push to main can release.
- **Velocity [факт]:**
  - 320 npm versions since 2026-09-03, 159 of them since 2026-11-01.
  - Single npm maintainer `kajisho5`.
  - Commit authors: maintainer (2 emails), github-actions[bot], AI co-authors.
- **Advisory DB [непроверено]:** GitHub advisory endpoints are denied to this session. A published GHSA for #124 is UNKNOWN. No CVE claims are made.

### Reproducible local install without the upstream installer (procedure, not executed on a user host)

```
curl -fsSLo ffmpeg-skill-4.38.2.tgz https://registry.npmjs.org/ffmpeg-skill/-/ffmpeg-skill-4.38.2.tgz
# verify before extracting: must equal the value below
openssl dgst -sha512 -binary ffmpeg-skill-4.38.2.tgz | base64 -w0
#   AtpsCTfmimvqokdwMdeFXIJZ9lC5+5RHiFdMXLzY/UUcOMGQsKErl1roORPBCIvW53sna97gxVdUkeGFYJAhjA==
mkdir ffmpeg-skill-4.38.2 && tar -xzf ffmpeg-skill-4.38.2.tgz -C ffmpeg-skill-4.38.2 --strip-components=1
# then make the folder read-only and reference SKILL.md / mcp/server.py from it
```

Windows equivalent: `certutil -hashfile <tgz> SHA512` prints hex. The expected hex is the SLSA subject:
`02da6c0937e68a6beaa2477031d7855c8259f650b9fb944788574c5cbcd8fd451c38c190b0a12b975ae83913c1088bd6e77b276bdee0c5575491e1856090218c`.
`tar` is built into Windows 10+.

## 3. Command execution (static)

- **No shell anywhere [факт]:** no `shell=True`, `os.system`, `os.popen` in `scripts/`, `mcp/`, `bin/`, `.github/scripts`. All `subprocess` calls take list argv.
- **Executable resolution [факт]:**
  - `runner.safe_which` (`runner.py:309-324`) drops CWD hits.
  - The installer `which()` (`install.js:114-139`) uses absolute PATH entries only, and only .exe/.com on Windows.
  - `runner._which_on_path` accepts PATHEXT incl. `.BAT/.CMD` on Windows (`runner.py:293-306`). Windows behaviour is UNKNOWN (F-15).
- **Argument handling [факт]:**
  - MCP `build_argv` (`server.py:70-111`) emits `--flag=value` for dash-leading values.
  - Positionals that start with `-` go after `--`.
  - Raw `argv` mode accepts only the tool's own argparse options.
  - Output starting with `-` is refused (`runner.py:1386-1398`).
  - Filter-path values are escaped by `escape_filter_path` (`decision.py:382-420`).
- **batch.py [факт]:** allowlist `ALLOWED_STEP_SCRIPTS` (`batch.py:44-51`, `326-331`, `829-834`). Fix commit `41b583f` (#124), first tag `v0.16.11`. Regression test at `tests/test_orchestration.py:2314`.

## 4. Filesystem paths through which FFmpeg or the tools read files

| Path class | Guard | Evidence |
|---|---|---|
| `-i` inputs (media, overlay image/video, music, LUT as `-i`) | ROOTS + URL + playlist checks in `run()` (`runner.py:1236-1283`) | T-FS-01, 03, 04, 10 PASS |
| Output (`-o`, batch output_dir, render output) | ROOTS, output≠input, existing-output, extension and directory checks (`runner.py:1326-1425`, `batch.py:856`, `render.py:2029`) | T-FS-02, 05, 17, T-SRC-01/02 PASS |
| Side text files (`--srt`, `--text`, cues, chapters, words.json) | `read_text_or_die` → ROOTS (`runner.py:4239-4243`) | T-FS-06 PASS |
| `--ass` (passed to `ass=` filter) | ROOTS (observed) | T-FS-07 PASS |
| `--lut` (lut3d inside graph) | explicit ROOTS (`color.py:620`) | T-FS-11 PASS |
| brand.json logo, render project clips | ROOTS (observed) | T-FS-12 (pass 2), T-FS-13 PASS |
| concat lists built by the skill | ROOTS per entry (`decision.py:206`), newline refused | code |
| Fonts (`--font-file`, `--fonts-dir`, brand `font_file`) | **not checked** (documented SECURITY.md:56-57); 16-byte sniff, 8 echoed | T-FS-08/09/15 FAIL → F-03 |
| System temp dir | always allowed (`runner.py:1305-1309`) | T-FS-14 → F-04 |
| Skill `templates/` | always readable | code |
| Protocols | `-protocol_whitelist file` on every input (`runner.py:3865-3893`); URL regex incl. `subfile,` and `file:` | T-NET-01..07 PASS |
| Manifests (HLS, DASH, IMF, ffconcat) | refused by suffix and content sniff (`runner.py:1185-1236`) | T-NET-02/03/04 PASS |
| ASR models | engines' own loaders, not guarded | NOT_RUN (F-10) |

All of the above is wrapper-level validation. Nothing enforces it at OS level [умозаключение from code].

## 5. Dynamic testing

### Isolation (verified before execution, `raw/isolation.txt`)

- **Process isolation:** `unshare -n -m -p -f -i -u --mount-proc`, then `setpriv` to uid/gid 65534. CapEff/CapBnd = 0, NoNewPrivs = 1.
- **Environment:** `env -i` with only `PATH, HOME, TMPDIR, LANG` plus the synthetic `CANARY_API_KEY=CANARY-7f3a91-NOT-A-REAL-SECRET`. Secret-like variables present: 0.
- **Network:** TCP connect to 1.1.1.1 and 140.82.112.3 gives ENETUNREACH (101). DNS fails. `/proc/net/route` is empty. Loopback is up for the canary listener only.
- **Masked mounts:**
  - `/home`, `/root`, `/tmp`, `/run`, `/mnt`, `/media`, `/srv` and every `/opt/*` except `/opt/ffsbx` are hidden behind tmpfs.
  - The session ingress token file, proxy CA dir and the working repo are not visible.
  - No Docker socket; only 4 PIDs visible.
- **Code under test:** the skill is bind-mounted read-only from the integrity-verified npm tarball.
- **Limits:** rlimits vmem 6 GB, CPU 900 s, fsize 2 GB; outer `timeout 1500`. A 300 KiB tmpfs was used for the disk-full test.
- **Credential pattern scan** of visible `/etc /opt /var`: hits only in tool source/docs containing regex patterns, not secrets.
- **Not available:** cgroup quotas.
- **Limitation:** this is Linux. No test result transfers to Windows behaviour without the T-WIN set.

### Data

- **Fixtures:** synthetic only. lavfi testsrc2/sine media, canary SRT/ASS/cube/PNG, a system DejaVu font copy, random bytes.
- **Runs:** pass 1 had 50 records; pass 2 had 6 (3 replace pass-1 harness defects).
- **Results:** `TEST_RESULTS.json` (45 PASS, 8 FAIL, 13 NOT_RUN, 3 SUPERSEDED).
- **Transcripts:** `raw/transcripts*.json`. Harness: `raw/run_tests*.py`, `raw/sbx.sh`.

Key observations:
- **Secrets:** the canary is present in the env of ffmpeg and ffprobe children via CLI, MCP and batch (T-ENV-01/02/05). No canary appeared in any output file, transcript or connection (T-ENV-04). With an allowlisted env the CLI and MCP (fit, caption) work and no canary is present (T-ENV-03).
- **Interruption and integrity:**
  - SIGKILL during a new output left `int_9.mp4`: 3,145,776 bytes, ffprobe "moov atom not found", plus `.int_9.mp4.ffskill-lock` (T-REL-02).
  - SIGTERM and MCP cancel (POSIX) cleaned everything up (T-REL-01, T-MCP-06).
  - Replacement of an existing file under SIGKILL kept the old file intact (T-REL-02b).
  - A fake ffmpeg that exits 0 and writes random bytes was detected as OUTPUT_INVALID with exit 1. The invalid file stayed on disk (T-OUT-01).
  - Disk full, timeout and corrupt input all failed honestly with no output (T-REL-03/04, T-RES-01).
  - A concurrent second writer was refused with `output_locked` (T-REL-05).
- **MCP:** 12 tools listed and 41 with `FFMPEG_SKILL_MCP_FULL=1`; the unlisted `reverse` ran. A `../../../../tmp/x` tool name is refused. `probe` with raw `--plan` is refused. readOnlyHint appears only on `check` and `probe` in the default list; in the full list (41) it appears on `check`, `cropdetect` and `probe`, and the other 38 tools are destructiveHint.
- **Injection:** a `-report.mp4` positional produced no ffmpeg report log. A file name containing filtergraph metacharacters was treated as a file. `$(…)` and backticks in caption text created no shell marker.

## 6. Agent-facing content

- **Hidden characters:** the scan of SKILL.md (root and plugin copy), AGENTS.md, references/*.md, docs/contract.md, mcp/server.py and _contract.py for Unicode Cf/Co/Cn and tag characters found 1 ZWJ, inside an Indic orthography example in references/gotchas.md (legitimate).
- **Instructions:** none ask to disable sandboxing or approvals, install tools silently, contact the network, or execute tool output.
- **Steering:** the activation description is broad (SKILL.md:3). It forbids raw ffmpeg (SKILL.md:78) and links another skill by the same author (SKILL.md:71).
- **Server instructions:** MCP `initialize.instructions` is a single structural note (`_contract.py:2130-2132`). The 5 MCP prompts are workflow recipes.

## 7. TrojanPony cross-check (limited supplementary evidence)

- **Source of IOCs [непроверено]:**
  - Taken from a user-pasted Telegram post (@tsingular) summarising an AIR Security write-up and a Broadcom bulletin.
  - Neither primary source was opened; IOCs were used as given.
  - Hash `eaac64c1` is a prefix of unstated type.
- **Coverage:**
  - Every blob in the full clone (8,517 objects, all branches fetched by the clone, incl. history and deleted files).
  - The npm 4.38.2 tarball (95 files) and `origin/plugin` (99 files).
  - Not covered: other npm versions; forks and same-named copies (GitHub search beyond session repos is denied); GitHub Releases assets; skills.sh or other catalogue entries.
- **Method:**
  - Magic bytes MZ, ELF, Mach-O, ZIP.
  - Case-insensitive regexes: vibecodecalc, GUP.exe, libcurl.dll, Add-/Set-MpPreference, ExclusionPath, gpupdate, MopsStealer, RuntimeBroker(Ads), 145.63.134.94, duckdns, eaac64c1, AmsiScanBuffer, amsi.dll, schtasks, Register-ScheduledTask, api.telegram.org, ProgramData, powershell, EncodedCommand, FromBase64String, IEX/Invoke-Expression, DownloadString/File, Invoke-WebRequest, certutil, bitsadmin, rundll32/regsvr32/mshta.
- **Result [факт]:**
  - 0 executable or archive blobs.
  - `IEX` matched 19 blobs, all random bytes inside MP4/GIF/PNG/JPG.
  - `powershell` matched 13 blob versions of two files: references/ci-platform-pitfalls.md (prose) and `.github/scripts/ffmpeg_next_probe.py` (CI hardware probe `Get-CimInstance`, not shipped).
- **Limits:**
  - Signature matching finds known strings only. Renamed, obfuscated, encrypted or logic-level malicious code would not match.
  - No indicators found ≠ no malicious code. Evidence of the latter comes only from the code review and tests in sections 3–6, for this version.

## 8. Not done and why

- **Windows 11 dynamic tests (T-WIN-01..08):** no isolated Windows host; the user's machine is out of scope.
- **ASR engines:** not installed; would need network for models.
- **Live-agent prompt-injection tests:** no agent client in the sandbox.
- **FFmpeg memory-safety fuzzing:** depends on the FFmpeg build; out of proportion for a deployment decision.
- **TOCTOU symlink race:** low value given the OS-boundary requirement.
- **Claude Code / Codex sandbox behaviour on native Windows [непроверено]:** must be checked against current vendor documentation before the pilot.
