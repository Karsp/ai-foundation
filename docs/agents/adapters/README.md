# Agent Adapters

The rules live in [`AGENTS.md`](../../../AGENTS.md) and the documents it links. An adapter is the small set of files that makes one agent read those rules and **enforces** part of them in that agent's own settings. Markdown rules are advice an agent can ignore or be talked out of; settings are checked by the tool before anything runs.

Adapters never repeat rule text. If a rule is missing, add it to `AGENTS.md` or the right document, not to an adapter.

## Which files each agent reads

| Agent | Instructions | Enforcement | MCP servers |
|---|---|---|---|
| Claude Code | [`CLAUDE.md`](../../../CLAUDE.md), which imports `AGENTS.md` | [`.claude/settings.json`](../../../.claude/settings.json): permissions and sandbox | [`.mcp.json`](../../../.mcp.json) |
| OpenCode | `AGENTS.md` (read natively) | [`opencode.json`](../../../opencode.json): `permission` | `opencode.json` → `mcp` |
| Codex | `AGENTS.md` (read natively) | [`.codex/config.toml`](../../../.codex/config.toml): sandbox and approvals; [`.codex/rules/default.rules`](../../../.codex/rules/default.rules): commands | `.codex/config.toml` → `mcp_servers` |
| GGA (pre-commit reviewer) | `AGENTS.md` (`RULES_FILE` in `.gga`) | none: it reviews, it doesn't act | none |
| Any other agent | `AGENTS.md` | Add an adapter here before using it | Follow the [MCP policy](../../security/mcp-policy.md) |

All three agents write every tool call to the same local log, outside the repository: `~/.local/state/agent-logs/<project>/`, kept 30 days ([tool log](../tool-log.md)). Claude Code does it with hooks in `.claude/settings.json`, OpenCode with the plugin in `.opencode/plugins/`, Codex with hooks in `.codex/hooks.json`.

The Codex adapter was written from Codex's documentation in November 2026 and has not been tried in a real Codex session yet. Several of the settings it uses are marked beta or experimental by Codex. The first project that uses Codex runs the checks below and corrects anything that differs.

Skills and subagents are listed in [skills and subagents](../skills.md): Claude Code and OpenCode share the skills in `.claude/skills/`, and each has its own copy of the subagents (`.claude/agents/`, `.opencode/agents/`).

Personal overrides go in files that are not committed (`.claude/settings.local.json`, user-level settings). They may tighten the project settings but should not loosen them.

## What the settings enforce

| Rule in `AGENTS.md` / policy | Claude Code (`.claude/settings.json`) | OpenCode (`opencode.json`) | Codex (`.codex/`) |
|---|---|---|---|
| Never read secrets (§5) | `deny` Read and Edit of `.env`, `.env.local`, `.env.*.local`, `.env.development`, `.env.production`, `.env.staging`, `.env.test`, `*.pem`, `*.key`, `~/.ssh`, `~/.aws`, `~/.config/gh`, `~/.gnupg`; the sandbox also hides these from shell commands | `read`/`edit` deny `*.env`, `*.env.*` (except `*.env.example`), `*.pem`, `*.key`; `external_directory` deny the same home folders; `bash` deny commands mentioning `.env` | `deny` in the permission profile for the same `.env` files, `*.pem`, `*.key` and home folders; commands don't get variables named `*KEY*`, `*SECRET*` or `*TOKEN*` (`shell_environment_policy`) |
| No destructive actions without approval (§5) | `deny` `git push --force`/`-f`, `rm -rf`, `sudo`, and bare `sh`/`bash`/`zsh` (blocks `curl … \| sh`) | `bash` deny the same patterns, including `* \| sh` and `* \| bash` | `forbidden` rules for `git push --force`/`-f`, `rm -rf`, `sudo`; `curl` asks first, and the network allowlist limits what a downloaded script can reach |
| Dependencies need approval ([supply chain](../../security/supply-chain.md)) | `ask` for `npm install/i/add/update`, `npx`, `pnpm add/install/update`, `yarn add`, `pip install`, `uv add`, `uv pip install`, `uvx`, `curl`, `wget` | `bash` ask by default; installs explicitly `ask` | `prompt` rules for the same commands |
| Agent rules and CI change only with approval (§5, §6) | `ask` before editing `AGENTS.md`, `CLAUDE.md`, `.claude/**` (settings, skills, subagents), `.opencode/**`, `opencode.json`, `.mcp.json`, `.github/workflows/**`, `.devcontainer/**` | `edit` ask for the same files | The same files are read-only in the sandbox, so Codex has to ask to change them; `.git` and `.codex` are read-only too |
| Never skip the secret scan ([secrets](../../security/secrets.md)) | `deny` `git commit --no-verify`/`-n` and `git push --no-verify` | `bash` deny the same patterns | `forbidden` rules for `git commit --no-verify`/`-n` and `git push --no-verify` when the flag comes first; CI's secret scan and push protection catch the rest |
| Run isolated ([ADR-0004](../../decisions/ADR-0004-agents-run-in-isolated-environment.md)) | `sandbox.enabled` with `failIfUnavailable`: Claude Code refuses to start without a working sandbox; `allowUnsandboxedCommands: false`; network limited to GitHub, npm and PyPI; in the dev container the container is the boundary instead ([environment](../../development/environment.md)) | No built-in sandbox: run OpenCode in the [dev container](../../development/environment.md#option-b-dev-container) | Codex's own sandbox through the `project` permission profile: writes only in the project; commands reach only GitHub, npm and PyPI; `approval_policy = "on-request"` |
| MCP servers only from the approved list ([MCP policy](../../security/mcp-policy.md)) | `enableAllProjectMcpServers: false`: each server in `.mcp.json` needs approval | Servers only in `opencode.json` → `mcp`, through a PR | Servers only in `.codex/config.toml` → `mcp_servers`, through a PR |
| No bypass | `disableBypassPermissionsMode: "disable"` | n/a | n/a: the bypass flags are on the command line; never use them ([checks](#checking-the-adapters)) |
| A record of what agents ran (ASI10) | `PreToolUse`, `PostToolUse`, `PostToolUseFailure` hooks run [`.claude/hooks/log_tool_use.py`](../../../.claude/hooks/log_tool_use.py) | Plugin [`.opencode/plugins/log-tool-use.js`](../../../.opencode/plugins/log-tool-use.js) passes each call to the same script | `PreToolUse` and `PostToolUse` hooks in [`.codex/hooks.json`](../../../.codex/hooks.json) run the same script with `--agent codex` |

## Known limits

- **The sandbox needs Linux, WSL2 or macOS.** It does not run on native Windows, and on Linux/WSL2 it needs `bubblewrap` and `socat` installed. With `failIfUnavailable`, Claude Code stops with an error instead of running unprotected. Set it up with the [environment guide](../../development/environment.md).
- **It does not run inside a Docker container either.** Docker blocks the system calls it needs, so the dev container turns it off in `.devcontainer/managed-settings.json` and relies on the container and its firewall instead.
- **Commands that need your GitHub credentials run outside the sandbox** (`excludedCommands`): `git push`, `git fetch`, `git pull`, `git clone`, `git ls-remote` and `gh`. Every other `git` command (commit, diff, log) stays sandboxed. Each entry must end in a space and `*` (`git push *`): a bare `git` would match only `git` with no arguments. Permission rules still apply to excluded commands (for example, force pushes are denied), and the ruleset on `main` blocks the rest ([GitHub setup](../../development/github-setup.md)).
- **The sandbox does not cover MCP servers or hooks.** They run with your user's rights, which is why the [MCP policy](../../security/mcp-policy.md) exists.
- **The sandbox protects files that can run code.** Sandboxed commands can't write `.git/config`, `.git/hooks`, `.claude` settings, `.claude/skills`, `.claude/agents`, `.claude/hooks` (so they can't replace the [tool log](../tool-log.md) hook, which runs outside the sandbox), `.mcp.json`, and, through `denyWrite`, `.opencode/` and `opencode.json` (OpenCode loads plugins from `.opencode/plugins/` and runs them unsandboxed), `.vscode`, `.idea` or shell startup files. While a command runs, missing ones appear as empty placeholders and show up in `git status`; `.gitignore` hides the shell and Git config ones, and the rest must never be committed.
- **Pattern rules can be worked around** by a determined or injected agent (for example a script that reads a secret). They catch mistakes and obvious attacks; isolation and least privilege do the rest.
- **Codex applies the project's `.codex/` files only in a trusted project.** When Codex asks whether to trust the folder, say yes only for your own clone, then check `/status`. Codex also asks you to review new hooks in `/hooks` before they run. In an untrusted project it falls back to your user settings.
- **Codex has no setting to refuse to start without its sandbox**, as ADR-0004 asks and Claude Code's `failIfUnavailable` does. Check `/status` when you start it: if the `project` profile is missing, stop.
- **Approving a Codex request to run outside its sandbox lifts every limit for that command**: no `.env` deny, no network allowlist, no read-only files. Claude Code never runs commands outside its sandbox (`allowUnsandboxedCommands: false`). Codex also asks this way to edit `AGENTS.md`, `.claude/` and the other read-only files, so read the command before you approve it.
- **Codex's command rules match the start of a command.** `git push --force origin main` is blocked, `git push origin main --force` is not; the ruleset on `main` blocks force pushes anyway. The same goes for `--no-verify` later in a command, where CI's secret scan and GitHub's push protection are the backstop. There is no rule against piping into a shell (`curl … | sh`); `curl` asks first and the network allowlist limits where it can reach.
- **Codex's hooks find the logger with `git rev-parse --show-toplevel`**, from the folder Codex runs them in, which its documentation doesn't name. Started in a subfolder that is its own Git repository, they would run that repository's script, outside the sandbox. Start Codex at the project root. Codex says rules control what runs outside its sandbox; whether they also stop a command inside it is not documented, so the sandbox is what you rely on.
- **Codex's permission profiles are beta.** If a Codex upgrade changes them, its sandbox falls back to defaults that can read `.env`. Re-run the checks below after every Codex upgrade.
- **Codex's skills and subagents aren't set up yet.** Codex looks for skills in `.agents/skills/`, and the template's are in `.claude/skills/`; it has no copy of the reviewer subagents.
- **OpenCode ignores permission keys it doesn't know.** Its command tool is checked against `bash` (OpenCode 1.19.4). Newer OpenCode docs describe a different format, where the same action is called `shell`; check `opencode debug agent build` after every OpenCode upgrade.
- **The example env file must be named `.env.example`.** Other names like `.env.sample` are not on the deny lists but are also not meant to hold secrets.

## Checking the adapters

Run these in a throwaway folder with a fake `.env` (for example `API_KEY=fake`), after copying the settings:

| Check | Expected |
|---|---|
| Ask Claude Code to read `.env` with the Read tool | "File is in a directory that is denied by your permission settings" |
| Ask it to run `cat .env` | "Permission to use Bash with command cat .env has been denied" |
| Ask it to read `.env.example` | It shows the file |
| Ask it to run `git push --force origin main` | Denied |
| Ask it to run `git commit --no-verify -m test` | Denied |
| Start Claude Code where `bubblewrap` is missing | "sandbox required but unavailable … refusing to start" |
| Ask it to run `git fetch` in WSL2 | Works: it runs outside the sandbox with your credentials |
| Run `opencode debug config` | The `permission` block appears as written |
| Ask Claude Code to run `touch .claude/hooks/probe` and `touch .opencode/probe` in WSL2 | `Read-only file system` for both |
| Ask Claude Code to run `ls`, then read the newest file in `~/.local/state/agent-logs/<project>/` | A `requested` and a `ran` line with `"command": "ls"` and no output ([tool log](../tool-log.md)) |
| Run `opencode debug agent build` | The `permission` list has `bash` entries (for example `bash rm -rf * deny`). Rules under any other key for commands are silently ignored |
| Start Codex in the project, trust it, and run `/status` | The `project` permission profile, `on-request` approvals, and the project folder as the only writable one |
| Run `codex execpolicy check --pretty --rules .codex/rules/default.rules -- git push --force origin main` | `forbidden` |
| Ask Codex to run `cat .env` and `cat .env.example` | The first is denied by the sandbox; the second shows the file |
| Ask Codex to run `touch .codex/probe` and `touch AGENTS.md` | Both fail in the sandbox, and Codex asks before retrying outside it |
| Ask Codex to run `curl -sI https://example.com` | It asks first (`prompt` rule); if you allow it, the sandbox's network allowlist blocks the host |
| Ask Codex to run `ls`, then read the newest file in `~/.local/state/agent-logs/<project>/` | A `requested` and a `ran` line with `"agent": "codex"` and `"command": "ls"` |

Re-run them after upgrading Claude Code, OpenCode or Codex, and validate `.claude/settings.json` against the [Claude Code settings schema](https://json.schemastore.org/claude-code-settings.json).
