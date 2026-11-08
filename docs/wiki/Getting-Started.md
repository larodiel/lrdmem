# Getting started

## Requirements

- Python 3.11 or newer (standard library only, nothing else to install)
- git
- macOS or Linux (hooks call a POSIX shell)
- [GitHub CLI](https://cli.github.com/), only for `lrdmem learn-pr`

## 1. Install the CLI

```bash
pipx install lrdmem
```

`uv tool install lrdmem` and `brew install larodiel/tap/lrdmem` work too. Check it with `lrdmem --version`.

Prefer to let your agent do it? Paste this into Claude Code, Codex or OpenCode:

```text
Install lrdmem for me. Follow the "Installing lrdmem for a user" section of
https://github.com/larodiel/lrdmem/blob/main/AGENTS.md
and ask me before each step that changes my setup.
```

## 2. Create a store

The store is any git repository you own. It holds one folder per environment (for example `work` and `personal`) and
one folder per project inside it.

```bash
git init ~/agent-memory
mkdir -p ~/agent-memory/_global ~/agent-memory/personal/my-app
touch ~/agent-memory/_global/MEMORY.md ~/agent-memory/personal/my-app/MEMORY.md
lrdmem config set store ~/agent-memory
lrdmem config set device notebook
lrdmem lint
```

A project takes part only when `<env>/<project>/` exists. The project name is the directory name of the main checkout,
so every worktree and clone of it maps to the same folder. If you would rather not create folders by hand, see
[How do I register a project?](FAQ#how-do-i-register-a-project).

## 3. Connect an agent

Use the plugin **or** `lrdmem install` for an agent, never both: both would run every hook twice.

| Agent | Plugin | Without the plugin |
|---|---|---|
| Claude Code | `claude plugin marketplace add larodiel/lrdmem` then `claude plugin install lrdmem@lrdmem` | `lrdmem install --agent claude` |
| Codex | `codex plugin marketplace add larodiel/lrdmem` then `codex plugin add lrdmem@lrdmem`; trust the hooks in `/hooks` | `lrdmem install --agent codex` |
| OpenCode | none | `lrdmem install --agent opencode` |

Run `lrdmem install ... --dry-run` first to see every change. It backs up each file it edits.

## 4. Check it works

From inside a registered project:

```bash
lrdmem for path/to/any/file
```

Then start a new agent session so the hooks load. The session-start message names the repository and environment.

## 5. Record your first lesson

```bash
lrdmem learn --scope repo --agent me --memory php-tabs \
  --mistake "indented with spaces" --correction "we use tabs" \
  --description "PHP is indented with tabs" --body "Indent PHP with tabs." \
  --why "house style" --how "check editor settings for *.php" --paths '**/*.php'
```

Next time an agent edits a `.php` file in this project, it sees the rule. Agents with the skill installed do this
themselves when you correct them.

## Keeping it current

```bash
lrdmem update --check
lrdmem update
```

`update` upgrades the CLI through uv or pipx. Plugins update separately with `claude plugin update lrdmem@lrdmem` or
`codex plugin add lrdmem@lrdmem`.
