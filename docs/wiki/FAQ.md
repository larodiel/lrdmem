# FAQ

## The basics

### How is this different from `CLAUDE.md` or `AGENTS.md`?

Those files belong to one agent on one machine and are loaded on every request whether they apply or not. lrdmem keeps
one store for all agents, shows each memory only when its triggers match the file or command in play, records why each
rule exists, and lets a rule be contested or retired when evidence says so.

### Which agents work?

Claude Code, Codex CLI and OpenCode, through the same hooks. Chat apps without hooks, such as Claude Desktop, read the
store through the read-only `lrdmem mcp` server.

### Does it send my memories anywhere?

No. The store is a git repository you own. lrdmem reaches the network only when you ask: `lrdmem sync` (or autopush) talks
to your git remote, `lrdmem learn-pr` uses the GitHub CLI, and `lrdmem update` asks PyPI for the latest version. No hook
calls the last two.

### Does it slow the agent down?

Hooks answer in about 100 ms. Approved checks have their own time limits: 8 s together after edits, 300 s at the end of
a task.

### Plugin or `lrdmem install`?

Either, never both for the same agent. Both would run every hook twice.

## Memories not showing up

### My memory isn't shown when the agent edits a file

Work through these in order:

1. `lrdmem for path/to/file` prints exactly what a hook would inject. If your memory is missing, the cause is below.
2. **No triggers.** A memory without `--paths` or `--commands` only appears in the session-start index. Add triggers
   with `learn --paths ... --commands ...`; they merge into the existing memory.
3. **State.** Hooks inject only active and contested memories. A candidate needs two independent supports first (see
   [How does a memory become active?](#how-does-a-memory-become-active)).
4. **Repository filter.** A memory in `<env>/_global/` with `triggers.repos` is shown only in those repositories.
5. **Project folder.** The repository takes part only if `<env>/<project>/` exists.
6. When `learn` reinforces a rule that already existed, it prints a `hint:` saying whether the rule was index only, had
   triggers that missed the files, or matched and was broken anyway.

### How do I register a project?

When `learn` says the repository isn't registered:

```bash
lrdmem enroll                       # lists the environments, then:
lrdmem enroll --env personal
```

To register every repository under a directory the first time a hook or write meets it:

```bash
lrdmem config enroll /path/to/repos personal
```

### Two environments have a project with the same name

Commands stop and ask for `--env`, and hooks inject nothing, rather than guess. Rename one of the checkouts or keep each
name in a single environment.

### What is `digest` telling me about "triggers never injected"?

The memory has file or command triggers, but no hook injected it in the period. Either the triggers are wrong, or the
rule has not come up. `lrdmem usage` lists them.

## How memories are made

### How does a memory become active?

A correction from you (`learn`, `learn-pr`) is active immediately. A candidate an agent extracted becomes active with
support from two independent sources: another agent, another device or another day. Repeating the same thing in one
session never counts. Refuted memories become contested, and a guessed cause stays a hypothesis until something
confirms it.

### Can I edit or delete a memory?

They are plain Markdown files. Edit them like any file and run `lrdmem lint`, which flags broken references and format
problems. `lrdmem revert REVISION` undoes one change lrdmem recorded.

### What is the difference between an experience and a memory?

An experience is what happened, written once and never edited. A memory is the reusable lesson that points at the
experiences behind it. `lrdmem why NAME` shows the timeline.

### Can I keep personal facts out of repository-specific memories?

Yes. `--scope global` is for facts about you, and it is refused when the text names the current repository, a ticket id
or files. `lrdmem lint` flags the same leaks in existing memories.

## Security

### Can an agent run any command through lrdmem?

No. A check command runs only if its exact text is approved on this device with `lrdmem allow`, which asks for a yes in
an interactive terminal and refuses in an agent's shell. Editing the command needs a new approval. File names reach the
command as arguments, never spliced into it.

### Are secrets stored?

lrdmem refuses secrets in every field it writes, including ones hidden inside quoted output. Don't rephrase to get past
it.

### Can the MCP server change my store?

No. It has fixed read-only tools, validates every argument, and never turns an argument into a flag or a path.

## Sync

### How do I sync between computers?

Give the store a remote and run `lrdmem sync`, or turn on `lrdmem config autopush on` for the device. See the README's
[Sync between computers](https://github.com/larodiel/lrdmem#sync-between-computers).

### Two computers changed the same memory

Sync stops before pushing, keeps your local commit and leaves the repo clean. Redo the pull by hand, resolve it like
any git conflict, then run `lrdmem sync` again. Experiences never conflict, because each one is a new file.

### What is not synced?

The device config, the hooks and skill that `lrdmem install` wrote, and approved check commands. Approve checks on
each computer after reading them.

## Updating

### How do I update lrdmem?

```bash
lrdmem update --check     # exit 1 when a newer version exists
lrdmem update             # uv tool upgrade lrdmem, or pipx upgrade lrdmem
```

If lrdmem was installed another way, `update` prints the command to run. Plugins update separately: `claude plugin
update lrdmem@lrdmem` or `codex plugin add lrdmem@lrdmem`.

### Will an update break my store?

Format changes have been additive so far: the lint of the 0.1.0 release accepts a store written by 0.2.0. Run `lrdmem lint` after
updating. `lrdmem migrate` (a dry run until `--apply`) repairs memories written before the v2 model.

## Still stuck?

Run `lrdmem lint` and `lrdmem digest` first, then open an issue at
[github.com/larodiel/lrdmem](https://github.com/larodiel/lrdmem/issues) with the output.
