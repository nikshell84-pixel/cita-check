# HANDOFF — ffmpeg-skill security audit (for owner and AQR)

## 1. Decision

- **Target:** `kajisho5/ffmpeg-skill` v4.38.2, commit `3d17e37df66c6d4ecc12ec03a93d56b55c83d828`.
- **Pinned artifact:** npm `ffmpeg-skill-4.38.2.tgz`.
  - sha512: `AtpsCTfmimvqokdwMdeFXIJZ9lC5+5RHiFdMXLzY/UUcOMGQsKErl1roORPBCIvW53sna97gxVdUkeGFYJAhjA==`
  - hex: `02da6c0937e68a6beaa2477031d7855c8259f650b9fb944788574c5cbcd8fd451c38c190b0a12b975ae83913c1088bd6e77b276bdee0c5575491e1856090218c`
- **Repository verdict:** no malicious indicators; no CRITICAL/HIGH code vulnerabilities found in the tested Linux scope.
- **Deployment verdict: `LAB_ONLY`.** Blocker: Windows 11 (the target) is untested (F-15).
- **Preferred mode:** pinned skill CLI without MCP (option B), inside an external OS boundary. MCP (C) only if the agent's shell is restricted for media work.

## 2. What was verified / not verified

**Verified:**
- npm integrity and signature;
- SLSA provenance (to `release.yml@main`);
- tarball content byte-equal to the commit;
- no install hooks, no binaries in history, TrojanPony IOCs absent;
- no shell execution;
- protocol, playlist and manifest refusal (7/7, 0 connections);
- ROOTS on media, side files, LUT, logo, project, batch, symlinks and `..`;
- source and overwrite protection;
- honest failure reporting;
- batch #124 fix;
- MCP read-only `--plan` guard;
- cancellation on POSIX.

**Confirmed problems:**
- F-01: every child process gets the whole agent environment, secrets included.
- F-02: there is no path boundary without `FFMPEG_SKILL_ROOTS`.
- F-03: fonts are not checked against ROOTS, and the font check echoes the first 8 bytes of a non-font file.
- F-04: the temp directory is always allowed.
- F-05: SIGKILL leaves a broken file at the output path.
- F-06: `npx` without a version and the marketplace `plugin` branch are unpinned.

**Not verified:**
- Windows paths (junction, UNC, ADS, 8.3, case) and `taskkill` cancellation;
- `.bat` shim resolution;
- Claude Code / Codex sandbox and MCP environment behaviour on Windows;
- ASR engines;
- live-agent prompt injection;
- FFmpeg parser exploits;
- RAM bombs;
- TOCTOU;
- whether a GHSA exists for #124;
- the primary TrojanPony sources.

## 3. Minimum next step: Windows lab checklist (disposable Win 11 VM / Windows Sandbox, synthetic media only)

| ID | Check | PASS criterion |
|---|---|---|
| T-WIN-01 | Junction inside ROOTS → outside folder (`mklink /J`), used as input and as output dir | refused `path_outside_roots` |
| T-WIN-02 | `\\localhost\C$\...` and `\\?\C:\...` paths for files outside ROOTS | refused |
| T-WIN-03 | Input/output `C:\root\a.mp4:ads` | refused or stays inside ROOTS, no data outside |
| T-WIN-04 | ROOTS `C:\Media\Proj`, path `c:\MEDIA\proj\..\Other\x.mp4` and its 8.3 alias | refused |
| T-WIN-05 | MCP `notifications/cancelled` during an encode to a new file | check for a partial file and stale `.ffskill-lock` at the target (expected by code: present) |
| T-WIN-06 | `ffmpeg.cmd` earlier on PATH than ffmpeg.exe | which binary runs; no argument injection |
| T-WIN-07 | Claude Code + Codex Desktop: MCP server env (canary variable set for the client) and whether unlisted tools are reachable by the model | canary absent when launched via allowlist wrapper; unlisted tools not offered |
| T-WIN-08 | Gyan.FFmpeg build: repeat T-NET-01..07 and T-FS-06/07/11 | same as Linux |

Reuse `raw/run_tests.py` logic. Its paths and the PATH-wrapper canary need porting to Windows.

## 4. Required controls (all, for any use beyond the lab)

1. **OS boundary:** the process reads and writes only `<project>\media` plus a dedicated temp. Source footage is a copy or read-only (NTFS ACL).
2. **Minimal environment:** start the agent or MCP server with an allowlisted env and no tokens or keys.
   - Linux equivalent proven in T-ENV-03: `PATH, HOME, TMPDIR, LANG, FFMPEG_SKILL_ROOTS`.
   - Windows candidate set [непроверено]: `PATH, PATHEXT, SystemRoot, WINDIR, USERPROFILE, TEMP, TMP, LANG, FFMPEG_SKILL_ROOTS`.
3. `FFMPEG_SKILL_ROOTS=<project>\media`, with `TEMP`/`TMP` inside it.
4. No network for the skill process or VM. `--transcribe` stays off.
5. **Install by extraction:** download the tarball, check the sha512 above, extract and make the folder read-only. Never `npx ffmpeg-skill` without a version. No marketplace plugin.
6. **Success rule:** `status: completed` + exit 0 + an independent ffprobe check. Write to staging, then promote. Clean `*.ffskill-lock` files and partial outputs after a cancel or crash.
7. **Approvals:** agent approvals stay on. Approving `render`/`batch` counts as approving all tools. For MCP, set `FFMPEG_SKILL_MCP_TOOLS` to the minimal subset.

## 5. Owner decisions needed

- Which OS boundary to use on Windows 11 (VM, Windows Sandbox, separate local account, WSL2/container). This changes host configuration and is outside this audit's authority.
- Whether Codex and Claude Code will use B (skill folder) or C (MCP) per project.
- Upgrade policy: re-pin only after reviewing the diff; upstream shipped 159 versions in November.

## 6. AQR pointers

| Item | Location |
|---|---|
| Findings | `FINDINGS.json`: F-01…F-15, each with code location, evidence, mitigation and residual risk |
| Tests | `TEST_RESULTS.json`: 45 PASS, 8 FAIL, 13 NOT_RUN, 3 SUPERSEDED harness-defect records, each with its replacement |
| Isolation proof | `raw/isolation.txt`, sandbox `raw/sbx.sh` |
| Harness | `raw/run_tests.py`, `raw/run_tests2.py`, `raw/count_ann.sh` |
| Transcripts | `raw/transcripts*.json` |
| Limits | All dynamic results are Linux / FFmpeg 6.1.1 / Python 3.13. The IOC scan is signature-based: absence of indicators is not proof of absence of malicious code. |
