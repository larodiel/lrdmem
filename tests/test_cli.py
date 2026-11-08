import io
import unittest
from contextlib import redirect_stdout

from lrdmem import __version__
from lrdmem.cli import main


class CliTest(unittest.TestCase):
    def test_version(self):
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit) as cm:
            main(["--version"])
        self.assertEqual(cm.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), f"lrdmem {__version__}")


    def test_unconfigured_store_is_one_clear_line(self):
        import os
        from contextlib import redirect_stderr
        from unittest import mock
        for argv in (["find", "x"], ["lint"], ["sync"]):
            err = io.StringIO()
            with mock.patch.dict(os.environ, {}), redirect_stderr(err):
                os.environ.pop("LRDMEM_STORE", None)
                self.assertEqual(main(argv), 1)
            self.assertEqual(err.getvalue(), "lrdmem: no store configured — run 'lrdmem config set store <path>' "
                                             "or set LRDMEM_STORE\n")


    def test_version_has_one_source(self):
        import tomllib
        from pathlib import Path
        data = tomllib.loads((Path(__file__).parent.parent / "pyproject.toml").read_text())
        self.assertNotIn("version", data["project"])
        self.assertIn("version", data["project"]["dynamic"])
        self.assertEqual(data["tool"]["setuptools"]["dynamic"]["version"], {"attr": "lrdmem.__version__"})


    def test_docs_document_the_cli(self):
        from pathlib import Path
        root = Path(__file__).parent.parent
        text = (root / "README.md").read_text() + (root / "docs" / "guide.md").read_text()
        for needle in ("kind: obligation", "check:", "lrdmem allow", "lrdmem check --on", "config autopush",
                       "learn-pr", "collaborators", "GitHub remote", "--why", "--how", "--paths", "--repos",
                       "install --agent opencode` copies the plugin",
                       "recall", "consolidate", "feedback", "memory propose", "experience add"):
            self.assertIn(needle, text)

    def test_readme_documents_every_command_and_option(self):
        import argparse
        from pathlib import Path
        from unittest import mock
        readme = (Path(__file__).parent.parent / "README.md").read_text()
        grabbed = {}

        def grab(parser, *args, **kwargs):
            grabbed.setdefault("p", parser)
            raise SystemExit(0)

        with mock.patch.object(argparse.ArgumentParser, "parse_args", grab), self.assertRaises(SystemExit):
            main(["--help"])
        todo = [("lrdmem", grabbed["p"])]
        while todo:
            prefix, parser = todo.pop()
            for action in parser._actions:
                if isinstance(action, argparse._SubParsersAction):
                    todo += [(f"{prefix} {name}", sub) for name, sub in action.choices.items()]
                    continue
                if prefix != "lrdmem":
                    self.assertTrue(f"`{prefix}" in readme, f"README lacks a section for {prefix}")
                for flag in action.option_strings:
                    if flag not in ("-h", "--help"):
                        self.assertTrue(flag in readme, f"README lacks {prefix} {flag}")

    def test_wiki_pages_name_only_real_commands_and_flags(self):
        import argparse
        import re
        from pathlib import Path
        from unittest import mock
        grabbed = {}

        def grab(parser, *args, **kwargs):
            grabbed.setdefault("p", parser)
            raise SystemExit(0)

        with mock.patch.object(argparse.ArgumentParser, "parse_args", grab), self.assertRaises(SystemExit):
            main(["--help"])
        commands = {name: sub for action in grabbed["p"]._actions if isinstance(action, argparse._SubParsersAction)
                    for name, sub in action.choices.items()}
        pages = sorted((Path(__file__).parent.parent / "docs/wiki").glob("*.md"))
        self.assertTrue(pages)
        for page in pages:
            fenced = False
            for line in page.read_text().splitlines():
                fenced ^= line.startswith("```")
                for name in re.findall(r"`lrdmem ([a-z][a-z-]*)", line) + (
                        re.findall(r"^\s*lrdmem ([a-z][a-z-]*)", line) if fenced else []):
                    self.assertIn(name, list(commands), f"{page.name} names an unknown command: lrdmem {name}")
                    known = {f for a in commands[name]._actions for f in a.option_strings}
                    if re.match(r"\s*lrdmem " + name + r"\b", line):
                        for flag in re.findall(r"(?<![\w-])(--[a-z][a-z-]*)", line):
                            self.assertIn(flag, known, f"{page.name}: lrdmem {name} has no {flag}")


if __name__ == "__main__":
    unittest.main()


class EnrollCommandTest(unittest.TestCase):
    def setUp(self):
        import os
        import subprocess
        import tempfile
        from pathlib import Path
        from unittest import mock
        from tests.fixtures import make_store
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        tmp = Path(t.name)
        self.root = make_store(tmp, {"work/_global/a.md": "---\nname: a\ndescription: d\n---\n"})
        self.repo = tmp / "app"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        p = mock.patch.dict(os.environ, {"LRDMEM_STORE": str(self.root)})
        p.start()
        self.addCleanup(p.stop)
        old = os.getcwd()
        os.chdir(self.repo)
        self.addCleanup(os.chdir, old)

    def test_without_env_it_lists_the_environments_and_creates_nothing(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["enroll"]), 1)
        self.assertIn("work", out.getvalue())
        self.assertFalse((self.root / "work/app").exists())

    def test_with_env_it_registers_the_repository(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["enroll", "--env", "work"]), 0)
        self.assertEqual(out.getvalue().strip(), "work/app")
        self.assertTrue((self.root / "work/app/MEMORY.md").is_file())
