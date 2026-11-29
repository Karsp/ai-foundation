# Updating a project from the template

A repository created with **Use this template** has its own history and no link back to the template, so later template fixes (a tighter agent setting, a new check, a security doc) don't reach it on their own. This page is how a project takes them, through an ordinary PR in the project. The approach and the alternatives are in [ADR-0006](../decisions/ADR-0006-update-path-through-a-git-remote.md).

## What a project records

[`.template-version`](../../.template-version), at the root, says which template the project came from and which version it is at:

```toml
source = "https://github.com/Karsp/ai-foundation"
version = "v1.0"
project_owned = []
```

- **`version`** is a template tag, or a commit SHA when the project was created between releases. Set it in the PR that sets the project up: **Use this template** copies the template's `main`, so use the latest tag if `main` was at that tag, otherwise the commit SHA shown on the template's main page at that time. The script updates it on every update.
- **`project_owned`** lists files the project wrote for itself (glob patterns such as `"docs/runbooks/*"`). Besides these, the script never changes `README.md`, `docs/architecture/` or `docs/decisions/README.md`.

## Update

On a clean working tree, from the project's root:

1. **Pick the version** to update to, usually the latest [release](https://github.com/Karsp/ai-foundation/releases). Read its notes: they say which files changed and whether projects must act.
2. **Get the script from that version**, since the project's copy may be older (`template` is the remote the script adds; on a first update, add it yourself):

   ```bash
   git remote add template https://github.com/Karsp/ai-foundation   # first time only
   git fetch --no-tags template '+refs/tags/*:refs/template-tags/*'
   git show refs/template-tags/v1.1:scripts/update_from_template.py > /tmp/update_from_template.py
   ```

3. **See what would change:** `python3 /tmp/update_from_template.py --to v1.1 --dry-run`.
4. **Create a branch and update:** `git switch -c chore/<issue>-template-v1.1`, then `python3 /tmp/update_from_template.py --to v1.1`.
5. **Resolve what it lists**, then run `make ci`:
   - *Updated*: the template's change merged with the project's own edits to the same file.
   - *Added* and *Deleted*: files the template added, or removed when the project hadn't changed them.
   - *Conflicts*: both sides changed the same lines. Git left `<<<<<<<` markers; keep what the project needs.
   - *Yours, not changed*: project-owned files. Read the template's change with the `git diff` command it prints and copy what applies by hand.
   - *Skipped*: a file the project removed that the template changed, or one the project changed that the template deleted. Decide by hand.
6. **Open the PR** with the template version in the title, the release notes linked, and what you resolved by hand. It changes agent rules and checks, so the owner reviews it like any rule change ([autonomy policy](../agents/autonomy.md)).

Nothing is committed by the script. The template's tags are kept under `refs/template-tags/`, apart from the project's own tags, and a branch name given as `--to` is recorded as its commit, so `version` never moves by itself.

An agent can run these steps on a branch and open the PR, as for any Issue. Fetching from the template is reading the owner's own repository; the PR is where the owner approves what it brings in.

## Release notes

Each template release lists, for projects:

| Section | What it says |
|---|---|
| **Act now** | Security fixes and anything a project must take: the files and why |
| **Recommended** | Fixes and improvements worth taking at the next update |
| **Template only** | Changes that don't affect projects (the template's README, its own decisions) |
| **Files changed** | The list from `git diff --name-status <previous tag> <tag>` |

When you release, update `version` in the template's own `.template-version` to the new tag in the release PR, so projects created afterwards start from it.

## Limits

- A project created between releases records a commit SHA, which is fine; a wrong `version` makes the update re-apply or miss changes. When in doubt, compare a few files with the template (`git diff refs/template-tags/<tag> -- AGENTS.md`).
- Renames show as a delete and an add, so a renamed file the project changed comes out as *Skipped* plus *Added*.
- Moving several versions at once works the same way, but the PR is bigger; one release at a time is easier to review.
