# Starting a project: which template files to keep, adapt or remove

A repository created from this template starts with every file in it. The [guided setup](../setup/README.md) works through this list for you; this page is the reference it follows. Most of them are the rules and checks the project keeps; some must be filled in for the stack; a few only make sense in the template itself. Go through this list once, in the PR that sets the project up, and say in the PR what you removed.

- **Keep:** use as is. Change later only through a PR, like any rule.
- **Adapt:** fill in or extend for the project's stack and decisions.
- **Remove:** template-only. Delete it, or keep it knowing it describes the template, not the project.

## Rules and agents

| File | Action | Notes |
|---|---|---|
| `AGENTS.md`, `CLAUDE.md`, `opencode.json`, `.gga` | Keep | Agent entry points and adapters |
| `docs/agents/` | Keep | Contract, autonomy, handoff, skills. Change autonomy only through an ADR (`autonomy.md` §19) |
| `docs/agents/tool-log.md`, `.claude/hooks/`, `.opencode/plugins/`, `tests/test_log_tool_use.py` | Keep, adapt if needed | If the app has its own secret names (cookies, tokens), add them to the hook's redaction and a test case, as FinTrack did for `ft_access` and `ft_refresh` |
| `.claude/settings.json`, `.claude/agents/`, `.claude/skills/`, `.opencode/agents/` | Keep | Permissions, sandbox, reviewers and skills |
| `.mcp.json` | Keep | Empty until a server passes the [MCP policy](../security/mcp-policy.md) |
| `MASTER_PROMPT.md`, `docs/PROJECT_ARCHITECTURE_GUIDE.md` | Keep | Used to make the project's first decisions |
| `docs/setup/` | Keep | The [guided setup](../setup/README.md) records the project's answers in `decisions.toml` |

## Decisions and architecture

| File | Action | Notes |
|---|---|---|
| `docs/decisions/ADR-0001` to `ADR-0005` | Keep | Inherited decisions. The project's own ADRs continue from 0006 |
| `docs/decisions/ADR-0003-template-in-its-own-repository.md` | Keep or remove | About the template repository itself. Keeping it preserves the numbering; it changes nothing in the project |
| `docs/decisions/README.md` | Adapt | Add a row for each new ADR |
| `docs/architecture/ARCHITECTURE.md` | Adapt | Describe the project's system |
| `docs/architecture/layers.png` | Remove | The template's own diagram, used only by its README |

## Security

| File | Action | Notes |
|---|---|---|
| `SECURITY.md` | Keep | Check the reporting route fits the project |
| `docs/security/threat-model.md` | Adapt | Add the project's own risks and gaps (for example a runtime download, an exposed port) |
| `docs/security/supply-chain.md`, `secrets.md`, `mcp-policy.md` | Keep | Add project-specific notes where the stack needs them |
| `.env.example` | Adapt | The names (never the values) of the project's variables |

## Commands, CI and environment

| File | Action | Notes |
|---|---|---|
| `Makefile` | Adapt | Keep the target names; fill in install, `test`, the dependency audit in `security`, and `build` or `typecheck` ([CI guide](ci-template.md)) |
| `.github/workflows/ci.yml` | Adapt | Add the stack's steps from the example below |
| `docs/development/ci/app-ci.yml` | Remove after use | An example to copy from. Dependency review and CodeQL need GitHub Advanced Security on private repositories |
| `.github/workflows/devcontainer.yml` | Keep | Builds the dev container and tests its firewall |
| `.github/dependabot.yml` | Adapt | Uncomment the block for the project's package manager |
| `.github/ISSUE_TEMPLATE/`, `.github/PULL_REQUEST_TEMPLATE.md` | Keep | |
| `.pre-commit-config.yaml`, `.markdownlint-cli2.yaml`, `scripts/` | Keep | Checks on every commit and in CI |
| `.gitignore` | Adapt | Add the stack's build output and generated files |
| `.devcontainer/` | Adapt | Add the stack's tools to the `Dockerfile`, and a firewall list for each host the project needs. Turn off the provider lists you don't use. Changes widen or narrow the boundary, so they go through a PR |
| `docs/development/environment.md` | Adapt | Add what the project needs beyond the template's setup (a database, a runtime version) |
| `docs/development/github-setup.md`, `labels.md` | Keep | Follow the checklist; it creates the labels |

## Project pages

| File | Action | Notes |
|---|---|---|
| `README.md` | Adapt | Rewrite for the project: what it is, its status, how to run it. Drop the template's status line, layer diagram and "Start a new project" section |
| `CONTRIBUTING.md` | Keep | Adapt if the project takes outside contributions |
