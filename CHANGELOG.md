# Changelog

All notable changes to lrdmem. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
versions follow [Semantic Versioning](https://semver.org/). Releases before 0.3.0 are listed on the
[GitHub releases page](https://github.com/larodiel/lrdmem/releases).

## 0.4.0 - 2026-12-04

### Added

- Bot memory: lrdmem reads the home folders of long-running bots in place, so what a bot learned shows up next to
  the rest of its environment.
  - `lrdmem config bots PATH ENV` points at a bot root (each subfolder that is a bot home) or at one bot home;
    `--remove` stops reading it. The longest configured path sets a bot's environment.
  - Orca homes (`bot.json` and `MEMORY.md`, as in `~/.orca/bots/<bot>/`) and OpenClaw workspaces (`SOUL.md` and
    `MEMORY.md`) are recognised. Each `MEMORY.md` line, each `memory/<topic>.md` and an OpenClaw `USER.md` become
    memories; the Orca journal and OpenClaw daily logs become experiences. `SOUL.md`, `AGENTS.md` and `bot.json`
    are identity, not memory, and are left out.
  - Bot memories show up in `find`, `list` (`--json` rows carry `bot`) and the MCP tools, with `bot:<env>/<bot>/...`
    refs seen only from their environment. The store never resolves a `bot:` ref.
  - `lrdmem bots [NAME]` lists the bots and what each yields, or one bot's memories, experiences and problems;
    `--json` for scripts. `lint` reports bot problems by location.
  - A session started in a bot home gets the `_global/` and `<env>/_global/` indexes, not the bot's own memory,
    which its tool already loads. `learn` and `experience add` there take `--scope env`; `--scope repo` is refused.
  - `lrdmem install --agent claude` honours `CLAUDE_CONFIG_DIR` in place of `~/.claude`, so the Claude profile Orca
    runs its bots under gets the hooks and the skill; the hooks link auto-memory under the same directory.
- Teaching a bot: `lrdmem bots NAME --teach` prints the brief an agent follows, and the skill points to it when you
  ask your agent to teach a bot. The brief holds the bot's role from `SOUL.md`, what it already knows, the active
  memories of its environment and `_global/`, earlier teachings and the steps. The agent picks the few the role
  needs, shows you the batch, and sends what you approve to the bot's chat so the bot records them itself. lrdmem
  calls no LLM; the agent does the choosing.

### Security

- lrdmem never writes a bot home. Files there are opened read-only, without following symlinks and without blocking
  on a FIFO; symlinks, non-regular files and files over 256 KiB are skipped. Text that looks like a secret, also
  once a frontmatter escape is decoded, is withheld and reported by location only.
- The teaching brief puts its steps before any bot text and quotes the role line by line, so `SOUL.md` cannot
  pass a heading of its own off as part of the brief.

### Fixed

- The `config enroll` tests sat after the `__main__` block and never ran; they run now.

## 0.3.0 - 2026-11-09

### Added

- `lrdmem visualize`: opens the whole store as an interactive 3D map in your browser, so you can see how memories
  connect without walking the folders. It regenerates the page from the store on every run.
  - Colour is the environment, shape is the memory type (semantic, procedural, episodic, hypothesis, prospective,
    metacognitive), size is confidence and use.
  - State shows on the node: dashed for candidate, an amber rim for contested, hollow for superseded or obsolete.
  - Each kind of relation has its own line colour (`related_to`, `derived_from`, `occurred_in`, `supports`,
    `contradicts`, `caused_by`, `resolved_by`, `generalizes`, `supersedes`, plus evidence); proposed relations are
    dashed. Memories with no relation sit on the outer shell.
  - Search lights up matches; clicking a node shows its description, confidence, experiences and neighbours.
  - A legend lists what your store actually contains.
  - One offline HTML file: it loads nothing from the network. `-o FILE` picks where it is written and `--no-open`
    skips the browser. Without `-o` it writes a private (0600) temporary file.
- A demo of the map in the README and on the website, built from an invented store.

### Changed

- `lrdmem graph --format html` now writes the same 3D page instead of the old flat one.
- Memory nodes in `lrdmem graph --format json` carry a `description`.
