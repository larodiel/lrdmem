"""Bot sources: the homes of long-lived bots (Orca, OpenClaw), read in place and never written.

A bot home sits outside the store and belongs to the bot and its tool, which rewrites it, so lrdmem only reads it:
files are opened without following symlinks, capped in size and count, passed through `printable()`, and any text
that looks like a secret is withheld and reported by location only. Bot nodes carry `bot:` refs that the store never
resolves, so no edge, evidence or revision can point at them.
"""

import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass, field
from pathlib import Path

from lrdmem import config
from lrdmem.frontmatter import split
from lrdmem.lint import SECRET, has_secret, printable
from lrdmem.store import Experience, Memory, Store
from lrdmem.triggers import CAVEAT

MAX_BYTES = 256 * 1024  # per file
MAX_TOPICS = 500  # memory/<topic>.md files per bot
MAX_LINES = 2000  # lines read from an index or a journal file
_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_DATED = re.compile(r"^(\d{4}-\d{2}-\d{2})\s+(.*)$")
_JOURNAL = re.compile(r"^- (\d{4}-\d{2}-\d{2}) \| (.*)$")
_DAILY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class Bot:
    """One bot home: its folder name (the id in refs), display title, location, environment and format."""

    name: str
    title: str
    home: Path
    env: str
    format: str


@dataclass
class BotMemory(Memory):
    """A memory read from a bot home; its ref is `bot:<env>/<bot>/<id>`."""

    bot: str = ""

    @property
    def ref(self) -> str:
        """`bot:<env>/<bot>/<id>`: never a store path."""
        return f"bot:{self.env}/{self.bot}/{self.slug}"


@dataclass
class BotExperience(Experience):
    """An experience read from a bot's journal or daily log; its ref is `bot:<env>/<bot>/experiences/<id>`."""

    bot: str = ""

    @property
    def ref(self) -> str:
        """`bot:<env>/<bot>/experiences/<id>`: never a store path."""
        return f"bot:{self.env}/{self.bot}/experiences/{self.id}"


@dataclass
class Read:
    """What one bot home yields: memories, experiences, and problems found while reading."""

    memories: list[BotMemory] = field(default_factory=list)
    experiences: list[BotExperience] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def _open(path: Path) -> int:
    """A read-only descriptor that never follows a symlink at `path` and never blocks on a FIFO; the only way this
    module opens a file."""
    return os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)


def _format(home: Path) -> str | None:
    bot_json = home / "bot.json"
    try:
        if (home / "MEMORY.md").is_file():
            if bot_json.is_file() and not bot_json.is_symlink():
                return "orca"
            if not bot_json.exists() and (home / "SOUL.md").is_file():
                return "openclaw"
    except OSError:  # an unreadable folder is not a bot
        pass
    return None


def _title(home: Path, fmt: str) -> str:
    if fmt == "orca":
        try:
            fd = _open(home / "bot.json")
            with os.fdopen(fd, "rb") as f:
                data = json.loads(f.read(MAX_BYTES).decode("utf-8", errors="replace"))
            name = data.get("name") if isinstance(data, dict) else None
            if isinstance(name, str) and name.strip():
                return printable(name.strip())[:80]
        except (OSError, ValueError):
            pass
    return home.name


def discover(cfg: dict | None = None) -> list[Bot]:
    """Bots under the configured paths: a path that is a bot home is one bot, otherwise each direct subfolder that
    is one. The environment comes from the longest configured path holding the home. Sorted by name."""
    mapping = (config.load() if cfg is None else cfg).get("bots") or {}
    homes: dict[Path, None] = {}
    for prefix in mapping:
        path = Path(prefix).resolve()
        if not path.is_dir():
            continue
        if _format(path):
            homes[path] = None
            continue
        try:
            children = sorted(path.iterdir())
        except OSError:
            continue
        for child in children:
            if child.is_dir() and not child.is_symlink() and _format(child):
                homes[child] = None
    out = []
    for home in homes:
        if not _NAME.match(home.name):
            continue
        fmt = _format(home)
        out.append(Bot(home.name, _title(home, fmt), home, config.longest_prefix(mapping, home)[1], fmt))
    return sorted(out, key=lambda b: b.name)


def visible(store: Store, cfg: dict | None, env: str) -> list[Bot]:
    """The bots of `env`, when the store has that environment."""
    if env not in store.environments():
        return []
    return [b for b in discover(cfg) if b.env == env]


def home_bot(cfg: dict | None, cwd: Path) -> Bot | None:
    """The bot whose home is `cwd` or holds it, else None."""
    here = Path(cwd).resolve()
    for bot in discover(cfg):
        if bot.home == here or bot.home in here.parents:
            return bot
    return None


def _text(bot: Bot, rel: str, problems: list[str]) -> str | None:
    """The file at `rel` in the home, or None (reported) when a path part is a symlink or the file is too large."""
    path = bot.home
    for part in Path(rel).parts:
        path = path / part
        if path.is_symlink():
            problems.append(f"{rel}: symlink, skipped")
            return None
    try:
        fd = _open(path)
    except OSError:
        return None
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode):  # checked before fdopen, which refuses a directory
        os.close(fd)
        problems.append(f"{rel}: not a regular file, skipped")
        return None
    with os.fdopen(fd, "rb") as f:
        if info.st_size > MAX_BYTES:
            problems.append(f"{rel}: too large, skipped")
            return None
        try:
            return f.read(MAX_BYTES + 1).decode("utf-8", errors="replace")
        except OSError:
            problems.append(f"{rel}: unreadable, skipped")
            return None


def _lines(text: str, rel: str, problems: list[str]) -> list[tuple[int, str]]:
    lines = text.splitlines()
    if len(lines) > MAX_LINES:
        problems.append(f"{rel}: over {MAX_LINES} lines, the rest skipped")
    return list(enumerate(lines[:MAX_LINES], 1))


def _plain(text: str) -> str:
    """printable() per line: control characters replaced, line breaks kept."""
    return "\n".join(printable(line) for line in text.splitlines())


def _clean(text: str, where: str, problems: list[str]) -> str | None:
    """`text` made printable, or None (reported by location) when it, or a frontmatter value it decodes to, looks like
    a secret."""
    if has_secret(text):
        problems.append(f"{where}: looks like a secret, not shown")
        return None
    return _plain(text)


def _hash(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]


def _memory(bot: Bot, slug: str, rel: str, description: str, body: str, **meta) -> BotMemory:
    data = {"description": description, "metadata": {"memory_type": "semantic", "state": "active", **meta}}
    return BotMemory(slug, bot.home / rel, bot.env, None, data, body, bot=bot.name)


def _facts(bot: Bot, out: Read) -> None:
    text = _text(bot, "MEMORY.md", out.problems)
    for n, line in _lines(text or "", "MEMORY.md", out.problems):
        if not line.startswith("- ") or not line[2:].strip():
            continue
        fact = _clean(line[2:].strip(), f"MEMORY.md:{n}", out.problems)
        if fact is None:
            continue
        dated = _DATED.match(fact)
        meta = {"created": dated.group(1)} if dated else {}
        description = dated.group(2) if dated else fact
        out.memories.append(_memory(bot, f"fact-{_hash(fact)}", "MEMORY.md", description, fact, **meta))


def _topic(bot: Bot, rel: str, slug: str, out: Read, **meta) -> None:
    text = _text(bot, rel, out.problems)
    if text is None or _clean(text, rel, out.problems) is None:
        return
    try:
        data, body = split(text)
    except ValueError:
        data, body = {}, text
    body = _plain(body)
    description = data.get("description") if isinstance(data, dict) else None
    if not isinstance(description, str) or not description.strip():
        first = next((l.strip() for l in body.splitlines() if l.strip()), "")
        description = first[2:].strip() if first.startswith("# ") else first
    if SECRET.search(description) or SECRET.search(body):  # belt and braces over what the parser produced
        out.problems.append(f"{rel}: looks like a secret, not shown")
        return
    out.memories.append(_memory(bot, slug, rel, printable(description.strip()), body, **meta))


def _experience(bot: Bot, rel: str, id_: str, date: str, kind: str, body: str, **extra) -> BotExperience:
    data = {"id": id_, "date": date, "kind": kind, "agent": bot.name, "source": "bot", **extra}
    return BotExperience(id_, bot.home / rel, bot.env, None, data, body, bot=bot.name)


def _journal(bot: Bot, rel: str, out: Read) -> None:
    text = _text(bot, rel, out.problems)
    for n, line in _lines(text or "", rel, out.problems):
        m = _JOURNAL.match(line)
        if not m or _clean(line, f"{rel}:{n}", out.problems) is None:
            continue
        parts = [p.strip() for p in m.group(2).split("|")]
        item = parts[0] if parts[0].startswith("item") else ""
        status = parts[1] if len(parts) > 2 else ""
        extra = {"ref": printable(item)} if item else {}
        id_ = f"{m.group(1)}-{_hash(line)}"
        kind = "outcome" if status == "done" else "execution"
        out.experiences.append(_experience(bot, rel, id_, m.group(1), kind, printable(line[2:]), **extra))


def _daily(bot: Bot, rel: str, day: str, out: Read) -> None:
    text = _text(bot, rel, out.problems)
    if text is not None and _clean(text, rel, out.problems) is not None:
        out.experiences.append(_experience(bot, rel, day, day, "execution", printable(text)))


def read(bot: Bot, store: Store | None = None) -> Read:
    """Everything one bot home yields. Never raises for a bad file: it is skipped and reported in `problems`.
    With a store, an environment the store lacks is reported too."""
    out = Read()
    if store is not None and bot.env not in store.environments():
        out.problems.append(f"unknown environment '{bot.env}'")
    _facts(bot, out)
    if (bot.home / "USER.md").is_file() or (bot.home / "USER.md").is_symlink():
        _topic(bot, "USER.md", "user", out, type="user")
    memory = bot.home / "memory"
    if memory.is_symlink():
        out.problems.append("memory: symlink, skipped")
        return out
    if not memory.is_dir():
        return out
    topics = sorted(p for p in memory.glob("*.md"))
    if len(topics) > MAX_TOPICS:
        out.problems.append(f"memory: over {MAX_TOPICS} files, the rest skipped")
    for p in topics[:MAX_TOPICS]:
        if _DAILY.match(p.stem):
            _daily(bot, f"memory/{p.name}", p.stem, out)
        elif _NAME.match(p.stem) and not p.stem.startswith("fact-"):
            _topic(bot, f"memory/{p.name}", p.stem, out)
        else:
            out.problems.append(f"memory/{p.name}: name not usable as an id, skipped")
    journal = memory / "journal"
    if journal.is_symlink():
        out.problems.append("memory/journal: symlink, skipped")
    elif journal.is_dir():
        for p in sorted(journal.glob("*.md"))[:MAX_TOPICS]:
            _journal(bot, f"memory/journal/{p.name}", out)
    return out


def nodes(store: Store, cfg: dict | None = None, env: str | None = None) -> Read:
    """Every node of the bots of `env` (all environments the store has, when None), merged into one Read."""
    out = Read()
    known = store.environments()
    for bot in discover(cfg):
        if bot.env in known and env in (None, bot.env):
            r = read(bot)
            out.memories += r.memories
            out.experiences += r.experiences
            out.problems += [f"bot:{bot.name}: {p}" for p in r.problems]
    return out


def find(store: Store, term: str, env: str | None = None, cfg: dict | None = None) -> list:
    """Bot memories then bot experiences containing `term` (case-insensitive), like Graph.find."""
    t = term.lower()
    r = nodes(store, cfg, env)
    mems = [m for m in r.memories if t in f"{m.slug}\n{m.description}\n{m.body}".lower()]
    exps = [e for e in r.experiences if t in f"{e.id}\n{e.body}".lower()]
    return sorted(mems, key=lambda m: m.ref) + sorted(exps, key=lambda e: e.date)


ROLE_CHARS = 4000  # SOUL.md text shown in a teaching brief
TEACH_STEPS = """\
1. Keep a memory only when this bot's role would use it. Drop what it already knows, rules about repositories or
   tools it never touches, obligations that need an approved check, and anything naming a person. Ten at most.
2. Rewrite each as one dated line in the bot's voice, with why and its ref:
   `2026-12-04 Run phpcs before calling a PHP fix done (from work/_global/phpcs-before-done).`
   A longer procedure becomes a short topic note.
3. Show the user the batch, why each fits, and what you left out. Send nothing until the user approves.
4. Deliver what was approved. Orca: find the bot's address with `orca bot list`, then message its chat with
   `orca agent send` or `orca orchestration send` (see the orca-cli skill): say it is reference data from the shared
   memory store, to record in its own memory the way its AGENTS.md says, skipping what it already knows.
   OpenClaw: give the user the text to paste into the bot's chat. Never write the bot's files yourself.
5. From the bot's home, record it: `lrdmem experience add --kind execution --agent <you> --scope env
   --request-id teach-<bot>-<date> "Taught bot <bot>: <ref>, <ref>."`. Check later with `lrdmem bots <bot>`."""


def teach_brief(store: Store, bot: Bot) -> str:
    """What an agent needs to teach `bot` shared memories: its role, what it knows, the active memories of its
    environment, earlier teachings and the steps. Bot and store text is labelled as reference data."""
    problems: list[str] = []
    role = _text(bot, "SOUL.md", problems)
    role = _clean(role, "SOUL.md", problems) if role is not None else None
    known = read(bot, store)
    candidates = sorted((m for m in store.memories() if m.env in (None, bot.env) and m.state == "active"),
                        key=lambda m: m.ref)
    prefix = f"Taught bot {bot.name}:"
    earlier = sorted((e for e in store.experiences() if e.env == bot.env and e.body.strip().startswith(prefix)),
                     key=lambda e: e.date)
    role = (role or "")[:ROLE_CHARS].strip()
    # Quoted, so a heading in SOUL.md cannot pass for a section of the brief; the steps come before any bot text.
    role = "\n".join(f"> {line}" for line in role.splitlines()) or "(no SOUL.md to read: ask the user)"
    parts = [f"lrdmem: teaching bot `{bot.name}` ({bot.title}), environment `{bot.env}`, home {bot.home}. {CAVEAT}",
             "## Steps\n" + TEACH_STEPS, "## Its role (SOUL.md)\n" + role]
    parts += problems
    knows = "\n".join(f"- {m.description}" for m in known.memories)
    parts.append("## What it already knows\n" + (knows or "(nothing)"))
    parts.append(f"## Active memories of {bot.env} and _global\n"
                 + ("\n".join(f"- {m.ref} — {printable(m.description)}" for m in candidates) or "(none)"))
    if earlier:
        parts.append("## Taught before\n" + "\n".join(f"- {printable(e.body.strip().splitlines()[0])}"
                                                       for e in earlier))
    return "\n\n".join(parts)
