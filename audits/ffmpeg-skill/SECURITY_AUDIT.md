# SECURITY AUDIT — ffmpeg-skill 4.38.2

| | |
|---|---|
| Repository | https://github.com/kajisho5/ffmpeg-skill |
| Revision | `3d17e37df66c6d4ecc12ec03a93d56b55c83d828` (tag `v4.38.2`, latest at 2026-12-01) |
| Artifact | npm `ffmpeg-skill@4.38.2`, `sha512-AtpsCTfmimvqokdwMdeFXIJZ9lC5+5RHiFdMXLzY/UUcOMGQsKErl1roORPBCIvW53sna97gxVdUkeGFYJAhjA==` |
| Target use | Claude Code and Codex Desktop on Windows 11 x64, local video processing (Animation Lab, ReelSong Lab, AI-студия для REELS) |
| Mode | Read-only static review + isolated dynamic tests on Linux (no network, nobody uid, empty env, synthetic data) |
| Date | 2026-12-01 |
| Companion files | `FINDINGS.json`, `TEST_RESULTS.json`, `EVIDENCE.md`, `HANDOFF.md`, `raw/` |

## 1. Executive summary

**Repository verdict.** No malicious code or payloads were found in this revision. The code is unusually security-conscious for an agent skill:
- no shell;
- local-only protocol whitelist on every FFmpeg input;
- playlist and manifest refusal;
- output≠input and overwrite guards;
- an opt-in path boundary;
- honest failure reporting;
- integrity-verified npm provenance.

It has design gaps that matter for an agent deployment:
- secrets in the agent environment are inherited by every child process (F-01);
- there is no filesystem boundary by default (F-02);
- the boundary, when enabled, has documented holes for fonts and the temp directory (F-03, F-04);
- a hard-killed new output leaves a broken file at the final path (F-05);
- update channels are unpinned and fast-moving (F-06).

**Deployment verdict: `LAB_ONLY`.** The target platform (Windows 11 with Claude Code / Codex Desktop) was not tested dynamically (F-15, eight NOT_RUN tests). This is a critical UNKNOWN and blocks any pilot on real project media. Every other blocking item can be closed with external controls that this audit already showed workable (T-ENV-03).

No absolute security guarantee is given.

## 2. Scope and method

- **Code:** full git history, the npm tarball (byte-identical to the commit) and the `plugin` branch.
- **Static review:**
  - installer;
  - MCP server;
  - process execution;
  - path and protocol guards;
  - batch/render orchestration;
  - ASR integration;
  - agent-facing text (SKILL.md, references, MCP instructions and prompts);
  - CI and release.
- **Dynamic:** 56 test records (50 + 6) in an isolated Linux sandbox. Isolation was verified before execution (EVIDENCE §5). Only synthetic media and canaries were used.
- **Excluded:**
  - the user's Windows machine;
  - real media and credentials;
  - ASR engines;
  - FFmpeg memory-safety fuzzing;
  - live-agent behaviour.

## 3. Architecture, entry points, trust boundaries

```
User / agent (Claude Code, Codex)  ──[A]──►  scripts/*.py  (CLI via agent shell)
                                    ──[B]──►  mcp/server.py (stdio) ──► scripts/*.py
scripts/*.py ──[C]──► ffmpeg / ffprobe (untrusted media parsers)   ──► files
             ──[D]──► fc-match/fc-scan, ASR engines (optional, 3rd party, network for models)
Installer:  npx ffmpeg-skill [setup] ──[E]──► ~/.claude/skills, ~/.agents/skills, ~/.cursor/skills
                                       └─► winget/brew/apt-get (setup only)
Upstream:   GitHub main ─► release.yml ─► npm (provenance) ; ─► branch `plugin` (no provenance)
```

| Boundary | Who controls the data | Enforcement found |
|---|---|---|
| [A]/[B] agent → tools | Model, possibly prompt-injected via media metadata/subtitles/file names | Argparse, MCP schema (hint), ROOTS (opt-in), overwrite/output guards — **wrapper-level** |
| [C] tools → FFmpeg | Attacker-supplied media | `-protocol_whitelist file`, URL/playlist/manifest refusal, timeouts — **wrapper-level**; parser memory safety = FFmpeg build |
| env → children | Agent process | **None** (full inheritance, F-01) |
| [D] ASR | Third-party packages and model hubs | None beyond absolute-path resolution (F-10) |
| [E] install/update | Upstream maintainer + CI | npm provenance (origin only); plugin branch unattested (F-06) |

**Blast radius without external controls:**
- everything the Windows user account can read or write;
- every secret in the agent's environment;
- network access through FFmpeg if a guard is bypassed.

**Blast radius with the recommended controls:**
- one project media folder;
- no secrets;
- no network.

## 4. Threat model coverage

| # | Threat | Assessment | Refs |
|---|---|---|---|
| 1 | Compromised upstream or maintainer | Real exposure through unpinned `npx` and the plugin branch. Mitigated by pinning the verified tarball. | F-06 |
| 2 | Malicious transitive dependency | NOT_APPLICABLE for the core (zero dependencies). Applies to optional ASR engines. | F-10 |
| 3 | Untrusted media / subtitles | Network and manifest vectors refused (7/7). Parser exploits are out of scope and contained only externally. | T-NET-*, F-01, F-12 |
| 4 | Malicious file names / metadata | Dash and filtergraph names handled; echoed line breaks escaped. Model-level effect UNKNOWN. | T-INJ-01/02, F-08 |
| 5 | Prompt injection via SKILL.md / tool text | No hidden or unsafe instructions. Activation is broad. | F-08 |
| 6 | Erroneous or over-broad agent action | Overwrite and source guards work. Without ROOTS any writable file can be replaced. | T-SRC-*, F-02 |
| 7 | Bypass of filesystem restrictions | ROOTS holds for media, side files, LUT, logo, project, batch, symlinks and `..`. Holes: fonts, temp. Wrapper-level only. Windows UNKNOWN. | T-FS-*, F-03/04/12/15 |
| 8 | Install/update compromise | Installer copies only, no lifecycle hooks. `setup` runs a package manager. Unpinned channels. | F-06 |

## 5. Findings (summary — full records in FINDINGS.json)

| ID | Sev | Conf | Status | Title |
|---|---|---|---|---|
| F-15 | HIGH | HIGH | UNKNOWN | Windows 11 behaviour (target) not validated |
| F-01 | MEDIUM | HIGH | CONFIRMED | Full env inheritance by all children (availability; no leak observed) |
| F-02 | MEDIUM | HIGH | CONFIRMED | No filesystem boundary unless FFMPEG_SKILL_ROOTS is set |
| F-05 | MEDIUM | MEDIUM | CONFIRMED (Linux) / SUSPECTED (Windows cancel) | Non-atomic new outputs; broken file left after hard kill or failed verification |
| F-06 | MEDIUM | HIGH | CONFIRMED | Unpinned update channels, mutable plugin branch, high release velocity, single maintainer |
| F-03 | LOW | HIGH | CONFIRMED | Font paths bypass ROOTS; 8-byte disclosure in error |
| F-04 | LOW | HIGH | CONFIRMED | Temp directory always allowed |
| F-08 | LOW | MEDIUM | CONFIRMED / UNKNOWN | Broad skill activation; untrusted metadata in model context |
| F-10 | LOW | MEDIUM | CONFIRMED (code) | ASR engines: network models, in-process 3rd-party code |
| F-12 | LOW | MEDIUM | SUSPECTED | Guards are wrapper-level (TOCTOU, no OS enforcement) |
| F-13 | LOW | HIGH | CONFIRMED | Only wall-clock limits; no CPU/RAM/disk quotas |
| F-07 | INFO | HIGH | CONFIRMED (by design) | MCP lists 12 of 41 tools; all callable; no server-side authz |
| F-09 | INFO | HIGH | CONFIRMED | Repo `.claude/settings.json` enables a 3rd-party marketplace (clone only) |
| F-11 | INFO | HIGH | CONFIRMED fixed | batch.py #124 traversal fixed in `41b583f`, regression test present |
| F-14 | INFO | MEDIUM | CONFIRMED (absence of listed IOCs) | TrojanPony indicators not found |

There are no CRITICAL findings. No CVE or GHSA is claimed for 4.38.2: advisory databases could not be queried from this session (UNKNOWN).

### Closing the questions from the previous checkpoint

**A. Secret isolation.**
- *Paths that inherit env:* every path inherits the full environment: CLI → ffmpeg/ffprobe, MCP → tool → ffmpeg, and batch → tool → ffmpeg (T-ENV-01/02/05).
- *Code locations:* `mcp/server.py:181` removes only two skill variables; `runner.py:3107` and `runner.py:3318` pass the environment through.
- *Availability vs leak:* availability is confirmed. A leak was not observed in outputs, transcripts or network (T-ENV-04).
- *Mitigation:* operation with a 5-variable allowlist works without code changes (T-ENV-03).

**B. Filesystem boundary.** See EVIDENCE §4.
- *Covered by FFMPEG_SKILL_ROOTS:*
  - every `-i` input and the output;
  - side text files, `--ass` and `--lut`;
  - brand logo;
  - render project clips;
  - batch output_dir;
  - concat entries;
  - symlink and `..` aliases.
- *Not covered:* fonts and the temp directory.
- *Entry points:* ROOTS applies to CLI and MCP alike, because the MCP server copies the environment (T-MCP-05). It also reaches orchestrated children (batch and render inherit it).
- *Wrapper vs OS:* it is wrapper-level path validation. The OS enforces nothing.

**C. MCP authority.**
- *12 listed vs 41 callable:* a documented context-size optimisation (`server.py:4-7`, `_contract.py:2116-2124`), not access control and not a vulnerability.
- *Where permissions are enforced:* only in the MCP client (per-tool approval) and in the env-driven ROOTS. The server has no authorization layer, which is normal for a local stdio server.
- *Practical consequences:*
  - approving `render` or `batch` approves the stage tools they run;
  - raw `argv` bypasses inputSchema but not argparse (T-INJ-03).
- *Untested:* whether Claude Code / Codex on Windows let the model reach unlisted names [непроверено; by the MCP model the client only offers listed tools].

**D. Supply chain.**
- *Integrity:* the npm 4.38.2 integrity and sha1 match the registry; the registry signature is verified.
- *Origin:* SLSA provenance verified to `release.yml@main`. Source commit `bd4d3c3` is the parent of the bump commit `3d17e37`.
- *Content:* all 95 files equal `3d17e37`.
- *Marketplace channel:* mutable `plugin` branch with no attestation. Its current content matches the audited commit.
- *Reproducible install:* possible from the pinned tarball with no upstream installer (EVIDENCE §2).
- *What this proves:* integrity and origin are verified; content safety is assessed only for 4.38.2 by this review.

## 6. Security gates

| Gate | Status | Scope / reason |
|---|---|---|
| SUPPLY-CHAIN-INTEGRITY | **PASS** (pinned npm 4.38.2 tarball) / **FAIL** (`npx` unpinned, marketplace plugin) | F-06; EVIDENCE §2 |
| COMMAND-EXECUTION-SAFETY | **PASS** (Linux) / UNKNOWN (Windows .bat/.cmd resolution) | No shell, list argv, `--` separation, batch allowlist; T-INJ-01..04, T-FS-16 |
| FILESYSTEM-ISOLATION | **FAIL** | Off by default; wrapper-level; font/temp holes; Windows UNKNOWN. Needs an external OS boundary. |
| SOURCE-ASSET-PROTECTION | **PASS** (wrapper-level, Linux) | T-SRC-01/02 (same path, `..` alias, hardlink); not an OS read-only guarantee |
| NETWORK-CONTAINMENT | **PASS** (core tools, Linux, without `--transcribe`) | T-NET-01..07, 0 connections; ASR excluded; not OS-enforced |
| SECRET-ISOLATION | **FAIL** (default) — PASS achievable externally (T-ENV-03) | F-01 |
| MCP-AUTHORITY-BOUNDARY | **UNKNOWN** | Server provides none by design; client-side enforcement on Windows untested (F-07, T-WIN-07) |
| PROMPT-INJECTION-RESISTANCE | **UNKNOWN** | Static content clean; no live-agent test (F-08, T-PI-01) |
| RESOURCE-CONTAINMENT | **FAIL** (non-critical) | Wall-clock only (T-RES-01); no CPU/RAM/disk quotas (F-13) |
| OUTPUT-INTEGRITY | **PASS** | No false success (T-OUT-01, T-REL-03/04, T-RES-01); independent probe matched (T-OUT-02) |
| FAILURE-RECOVERY | **FAIL** | Hard kill leaves a broken file at the final path (T-REL-02); Windows cancel is a hard kill by code (F-05) |
| WINDOWS-COMPATIBILITY | **NOT_RUN** | No Windows host; T-WIN-01..08 |

**Production blockers:**
- WINDOWS-COMPATIBILITY NOT_RUN;
- FILESYSTEM-ISOLATION FAIL;
- SECRET-ISOLATION FAIL;
- MCP-AUTHORITY-BOUNDARY UNKNOWN;
- FAILURE-RECOVERY FAIL. This one is acceptable only with a staging/promote discipline.

## 7. Deployment alternatives

| | A. Native FFmpeg CLI | B. Pinned skill CLI (no MCP) | C. Pinned skill MCP | D. Selective adaptation |
|---|---|---|---|---|
| Attack surface | FFmpeg only, but the agent composes raw args: all protocols, concat/HLS, arbitrary filters (`movie=`, `-f lavfi`), any output | FFmpeg + 47k lines stdlib Python; guards reduce FFmpeg surface; the agent still has a shell | Same as B plus a stdio JSON-RPC layer; media work possible without giving the agent a shell | Only what you copy; you own correctness |
| Effective permissions | Agent shell = user account | Agent shell = user account (skill rules are advisory) | Tool-level, set by the MCP client; server has none | Whatever you build |
| Filesystem isolation | None from the tool | ROOTS (opt-in, wrapper-level) | ROOTS via MCP `env` (T-MCP-05) | Whatever you build |
| Network exposure | FFmpeg protocols open unless the agent passes a whitelist | Refused at wrapper (T-NET) | Same as B | Depends |
| Secrets | Agent shell env | Inherited (F-01) unless wrapped | Inherited (F-01) unless the server is launched with an allowlisted env | Depends |
| Supply chain | FFmpeg build only | + one pinned tarball, zero dependencies | Same as B | Lowest code, highest maintenance |
| Operational complexity | Low, but the agent errs more (no probe/verify contract) | Low: Python + FFmpeg + one folder | Medium: MCP config per client and per OS | High |
| Update burden | FFmpeg only | Manual re-pin; upstream releases ~5×/day in November, so review diffs before upgrading | Same as B | Ongoing fork maintenance |
| Win 11 / Claude Code / Codex | Works everywhere | Skill folder for both agents; Windows untested | Both support stdio MCP [непроверено on Windows here]; Python launcher naming caveats | n/a |
| Value over A | baseline | Guards, verification, platform presets, honest failure docs | Same as B + structured calls, cancellation, no-shell option | Partial |

**Recommendation:**
- **Default: B** (pinned CLI) inside an external OS boundary. It is the minimal configuration that delivers the skill's safety rails and verification with the smallest moving parts. The boundary still has to come from outside; neither B nor C provides it.
- **Use C** only when you deliberately remove or restrict the agent's shell for media sessions. MCP is then the narrower authority surface:
  - launch the server through an env-allowlisting wrapper with `FFMPEG_SKILL_ROOTS` and a dedicated `TEMP`;
  - set `FFMPEG_SKILL_MCP_TOOLS` to the needed subset.
- **A** gives the agent more raw power with fewer guards. It is preferable only if the skill is rejected entirely.
- **D** is not recommended: forking a rapidly changing 47k-line codebase costs more than it saves.

## 8. Final verdict

- **Repository security verdict:** no malicious indicators and no CRITICAL/HIGH code vulnerabilities found in revision `3d17e37` within the tested Linux scope. Defensive design with documented gaps (F-01..F-05) and a supply-chain cadence risk (F-06).
- **Deployment security verdict:** **LAB_ONLY**.
- **Allowed scope now:**
  - a disposable Windows 11 VM or Windows Sandbox, or the Linux sandbox from `raw/sbx.sh`;
  - skill 4.38.2 extracted from the verified tarball;
  - synthetic or copied non-sensitive media;
  - no credentials on the machine;
  - network disabled;
  - CLI (B), with C allowed for comparison;
  - `--transcribe` disabled.
- **Required external controls for any use:**
  1. OS boundary: the process can read and write only one project media folder plus a dedicated temp. Sources are copies or read-only.
  2. Minimal environment: allowlisted variables only, no tokens or keys.
  3. `FFMPEG_SKILL_ROOTS` = project folder; `TEMP`/`TMP` = dedicated folder inside it.
  4. No network for the skill process (or the whole VM).
  5. Pinned artifact (sha512 above), installed by extraction, folder read-only. No `npx ffmpeg-skill`, no marketplace plugin.
  6. Success = `status: completed` AND exit 0 AND an independent ffprobe check. Clean `*.ffskill-lock` files and partial outputs after a cancel or crash; write to staging and promote.
  7. Agent approvals stay on. Allowing `render`/`batch` counts as allowing all tools.
- **Residual risks:**
  - FFmpeg/libass parser vulnerabilities (contained only by the OS boundary);
  - prompt injection via media metadata;
  - wrapper-level TOCTOU;
  - future upstream versions are unaudited;
  - Windows-specific path semantics until tested.
- **Minimum next step:** run the T-WIN-01..08 checklist (HANDOFF §3) in a disposable Windows 11 VM with the pinned tarball and synthetic media. If it passes, the deployment can move to `CONDITIONAL_PILOT` under controls 1–7.
- **Before production adoption:**
  - T-WIN set PASS;
  - live-agent prompt-injection test (T-PI-01) with Claude Code and Codex;
  - confirmation from current vendor documentation of how each agent sandboxes shell and MCP processes on native Windows;
  - a decision on upgrade review cadence.
