# ADR-0006: Projects take template updates through a Git remote and a three-way merge

- **Status:** Proposed
- **Date:** 2026-11-29
- **Deciders:** Karsp
- **Issue:** #32

## Context

A repository created with **Use this template** starts with its own history and no link back to the template. When the template gets a fix, projects created earlier don't receive it, and nothing in a project said which template version it came from. The pilot project, FinTrack, was created from commit `a507db9` and has since adapted many template files (the `Makefile`, CI, `.gitignore`, the threat model), so an update has to keep those changes. Any new tool would be a dependency under the [supply-chain policy](../security/supply-chain.md).

## Decision

Each project records its template version in `.template-version`. To update, `scripts/update_from_template.py` adds the template as the Git remote `template`, takes the changes between the recorded version and the chosen one, and applies them file by file with `git apply --3way`. Project-owned files are listed, never changed. The result is reviewed and merged as an ordinary PR in the project ([updating guide](../development/updating-from-template.md)).

## Alternatives considered

- **Copy files by hand, guided by the release notes:** no tooling, but it overwrites the project's changes to a file unless the person merges each one by hand, and files are easy to miss.
- **Cherry-pick template commits from the remote:** keeps history, but the template squash-merges, so each commit spans many files, and every commit since the recorded version has to be picked in order. The three-way merge of the whole difference gives the same result with one step.
- **Copier (`copier update`):** a tool built for this, but a new dependency, and the template would have to become a Copier template with its own config and answers file. Worth revisiting if the guided setup (#63) needs templating anyway.
- **`git merge` of the template's history (`--allow-unrelated-histories`):** brings the whole template history into the project, and the first merge conflicts on every file the project adapted.

## Consequences

- Projects need only Git and Python's standard library to update; nothing is installed.
- A file both sides changed merges like any Git merge: clean when the changes don't overlap, conflict markers when they do.
- Each project has to set `version` correctly when it starts, and the template has to bump its own `.template-version` at every release.
- Release notes follow a fixed format (Act now, Recommended, Template only, Files changed) so a project can decide quickly.
