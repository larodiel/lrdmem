# Use cases

Each recipe is one situation and the commands that handle it. Every command and option is in the
[README](https://github.com/larodiel/lrdmem#commands).

## Stop repeating the same correction

You told one agent to use tabs, and another agent on another machine does it wrong again.

```bash
lrdmem learn --scope repo --agent me --memory php-tabs \
  --mistake "indented with spaces" --correction "we use tabs" \
  --description "PHP is indented with tabs" --body "Indent PHP with tabs." \
  --why "house style" --how "check editor settings for *.php" --paths '**/*.php'
```

The rule is active right away and is shown to every agent that edits a matching file. Write the general rule, not
the incident.

## Make "always run the linter" a check, not advice

A memory with `kind: obligation` carries a command the hook runs after edits or at the end of a task. A failing stop
check blocks the end of the task, at most twice per session. The command runs only after you approve its exact text on
this device:

```bash
lrdmem allow            # list the pending checks
lrdmem allow phpcs-clean
```

An agent cannot approve its own checks. See the obligations section of the
[guide](https://github.com/larodiel/lrdmem/blob/main/docs/guide.md#obligations).

## Same lessons on two computers

Give the store a remote, then:

```bash
lrdmem sync
```

or turn on `lrdmem config autopush on` for a device, so session start pulls and the end of a task pushes. Sync never
force-pushes and stops on conflicts without resolving them. Approved check commands and the device config stay on
each computer.

## Company-wide rules for some repositories only

Put the memory in `<env>/_global/` and name the repositories it applies to:

```bash
lrdmem learn --scope env --repos app-one,app-two --agent me --memory no-ticket-ids ...
```

It is injected only in those repositories, and its line stays out of the session-start index of every other one.

## Turn PR review comments into rules

```bash
lrdmem learn-pr https://github.com/OWNER/REPO/pull/12 --agent claude
```

Only comments by the repository's owners, members and collaborators are stored. Each becomes an experience linked to
the memory it matches best, and the ones that match none are listed so you can decide.

## Record a decision and what you rejected

```bash
lrdmem learn --kind decision --alternatives "Redis: extra service to run" --revisit 2027-06-01 ...
```

The alternatives stay with the rule. Session start lists decisions past their revisit date, and `lrdmem digest` counts
them.

## See which memories earn their place

```bash
lrdmem usage      # what hooks injected, and the memories whose triggers never fired
lrdmem hot        # rules reinforced again and again: candidates for a check
lrdmem digest     # one read-only summary, exit 1 when something needs a person
```

`digest` changes nothing, so it fits a weekly scheduler entry, for example `0 9 * * 1 lrdmem digest || notify-send lrdmem`.

## Understand why a rule exists

```bash
lrdmem why php-tabs     # the experiences and revisions behind it, oldest first
lrdmem show php-tabs    # the memory, its evidence and relations
lrdmem graph -o brain.html
```

If a rule turns out wrong, `lrdmem feedback REF incorrect --note "..."` records it, and `lrdmem revert REVISION` undoes
a recorded change.

## Use the store from a chat window

Apps without hooks, such as Claude Desktop, can read the store through a read-only MCP server. Add this to
`claude_desktop_config.json`:

```json
{"mcpServers": {"lrdmem": {"command": "lrdmem", "args": ["mcp", "--cwd", "/path/to/repo"]}}}
```

It offers `memory_find`, `memory_show`, `memory_why`, `memory_list` and `memory_recall`. It has no write tool.

## Move from `bin/memory`

An existing `bin/memory` store works as is. Point lrdmem at it and replace the old hooks:

```bash
lrdmem config set store <path>
lrdmem lint
lrdmem install --agent claude --dry-run
```
