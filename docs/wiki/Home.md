# lrdmem

One shared memory for Claude Code, Codex and OpenCode, kept as Markdown in a git repository you own. When you correct
an agent, the lesson is stored once and shows up on every device, at the moment the agent touches the file it applies to.

- **[Getting started](Getting-Started)**: install, point lrdmem at a store, connect an agent.
- **[Use cases](Use-Cases)**: what to do with it, one recipe per situation.
- **[FAQ](FAQ)**: why a memory doesn't show up, sync, security, updates.
- **Reference**: every command and option is in the [README](https://github.com/larodiel/lrdmem#commands) and the
  [guide](https://github.com/larodiel/lrdmem/blob/main/docs/guide.md).

## In one minute

| You want | Run |
|---|---|
| Record a correction yourself | `lrdmem learn --scope repo --agent me --memory NAME ...` |
| See what an agent sees before editing a file | `lrdmem for path/to/file` |
| Know why a rule exists | `lrdmem why NAME` |
| Find the rules that keep being broken | `lrdmem hot` |
| See which memories are actually used | `lrdmem usage` |
| Get one summary of what needs attention | `lrdmem digest` |
| Update lrdmem | `lrdmem update` |

## How it fits together

- An **experience** is what happened (an error, a correction, a review comment, a check run). It is written once and
  never edited.
- A **memory** is the reusable lesson, with a type, a state and the experiences that back it.
- **Triggers** (file globs, commands, repositories) decide when a memory is shown.
- **Hooks** inject the memories that apply before edits and commands, and run approved checks after edits and at the
  end of a task.
