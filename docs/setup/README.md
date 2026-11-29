# Guided project setup

A project created from the template still has to make some choices before its first feature: who can see it, its stack, which agents work in it, and what it should do first. The guided setup asks them in a short conversation instead of making you read every guide first, then delivers the result as one PR for you to review ([Issue #63](https://github.com/Karsp/ai-foundation/issues/63)).

## How to run it

In the new repository, after the [GitHub setup checklist](../development/github-setup.md) and `make setup`, ask your agent to set up the project. Claude Code loads the [`setup-project`](../../.claude/skills/setup-project/SKILL.md) skill (you can also type `/setup-project`). OpenCode reads the same skill folder, but this skill has not been tested there yet. It asks which mode you want:

| Mode | Asks | Use it when |
|---|---|---|
| **Default** | The five project questions only | You want to start now and take the template's defaults |
| **Light** | Also the settings marked `light`: visibility, stack, package manager, agents, environment | You know your stack and want the files set up for it |
| **Full** | Every setting, including data, deployment, autonomy and the dev container's model providers | You want every early decision recorded from day one |

Every question, its default and the modes that ask it are in [`decisions.toml`](decisions.toml). After you confirm a summary of your answers, the agent records them there, applies them on a branch, runs `make ci`, opens the setup PR and drafts the first Issues for your OK.

## What it never does

- Merge anything, or approve its own changes.
- Ask for or record secrets.
- Change agent rules or autonomy. An answer that asks for that becomes a follow-up Issue.
- Change CI or the dev container firewall without your separate yes in the summary. Each change is listed in the PR's Security section.
- Record secrets, personal data or internal hostnames from free-text answers. It suggests a general wording instead and shows you the exact text before anything is committed.

## Changing an answer later

Open an Issue for the change (the agent's `new-issue` skill can draft it), then edit the answer in `decisions.toml` and the files it affects in that Issue's PR.

## Coming later

A standalone script that reads the same `decisions.toml`, for people who set up a project without an agent (Issue #63). A graphical version only if people ask for it.
