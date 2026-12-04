import io
import json
import os
import stat
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from lrdmem import config
from lrdmem.cli import main
from lrdmem.store import store_root


class ConfigTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)
        self.path = self.tmp / "cfgdir" / "config.json"
        p = mock.patch.dict(os.environ, {"LRDMEM_CONFIG": str(self.path)})
        p.start()
        self.addCleanup(p.stop)
        os.environ.pop("LRDMEM_STORE", None)

    def test_defaults_and_corrupt(self):
        cfg = config.load()
        self.assertEqual((cfg["store"], cfg["autopush"], cfg["allow"]), (None, {}, {}))
        self.assertTrue(cfg["device"])
        self.path.parent.mkdir()
        for bad in ("{nope", "[1]", '{"allow": 3, "autopush": "x"}'):
            self.path.write_text(bad)
            self.assertEqual(config.load()["allow"], {})
            self.assertEqual(config.load()["autopush"], {})

    def test_corrupt_file_is_never_overwritten(self):
        from contextlib import redirect_stderr
        self.path.parent.mkdir()
        for bad in ("{nope", "[1]"):
            self.path.write_text(bad)
            with self.assertRaises(config.ConfigError) as e:
                config.save(config.load())
            self.assertIn(str(self.path), str(e.exception))
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(["config", "set", "device", "x"]), 1)
            self.assertIn(str(self.path), err.getvalue())
            self.assertEqual(self.path.read_text(), bad)
        self.path.write_text("{}")
        config.save(config.load())  # a good file loaded later saves again
        self.assertIn("device", json.loads(self.path.read_text()))

    def test_save_modes_and_unknown_keys(self):
        cfg = config.load()
        cfg["extra"] = {"a": 1}
        config.save(cfg)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)
        self.assertEqual(config.load()["extra"], {"a": 1})
        self.assertEqual(json.loads(self.path.read_text())["extra"], {"a": 1})

    def test_save_cleans_temp_and_dir_mode_rules(self):
        self.path.parent.mkdir(mode=0o755)
        os.chmod(self.path.parent, 0o755)
        with mock.patch("os.replace", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                config.save(config.load())
        self.assertEqual(list(self.path.parent.iterdir()), [])
        config.save(config.load())
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o755)  # not ours to tighten

    def test_save_tightens_existing_lrdmem_dir(self):
        d = self.tmp / "lrdmem"
        d.mkdir()
        os.chmod(d, 0o755)
        with mock.patch.dict(os.environ, {"LRDMEM_CONFIG": str(d / "config.json")}):
            config.save(config.load())
        self.assertEqual(stat.S_IMODE(d.stat().st_mode), 0o700)

    def test_store_root_falls_back_to_config(self):
        with self.assertRaises(RuntimeError):
            store_root()
        config.save({**config.load(), "store": "/some/store"})
        self.assertEqual(store_root(), Path("/some/store"))
        with mock.patch.dict(os.environ, {"LRDMEM_STORE": "/env/store"}):
            self.assertEqual(store_root(), Path("/env/store"))

    def test_cli_config(self):
        def run(*a):
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(main(["config", *a]), 0)
            return out.getvalue()
        run("set", "store", "rel/dir")
        run("set", "device", "box")
        run("autopush", "on")
        run("autopush", "off", "--env", "work")
        shown = json.loads(run("show"))
        self.assertEqual(shown["store"], str(Path("rel/dir").resolve()))
        self.assertEqual((shown["device"], shown["autopush"]), ("box", {"*": True, "work": False}))

    def test_enroll_maps_a_checkout_group_to_an_environment(self):
        out = io.StringIO()
        group = self.tmp / "checkouts"
        with redirect_stdout(out):
            self.assertEqual(main(["config", "enroll", str(group), "work"]), 0)
        self.assertEqual(config.load()["enroll"], {str(group.resolve()): "work"})
        self.assertEqual(config.load()["enroll"] and json.loads(self.path.read_text())["enroll"],
                         {str(group.resolve()): "work"})

    def test_enroll_defaults_to_no_mapping(self):
        self.assertEqual(config.load()["enroll"], {})

    def test_bots_maps_a_bot_root_to_an_environment_and_removes_it(self):
        self.assertEqual(config.load()["bots"], {})
        root = self.tmp / "bots"
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["config", "bots", str(root), "work"]), 0)
            self.assertEqual(config.load()["bots"], {str(root.resolve()): "work"})
            self.assertEqual(main(["config", "bots", str(root), "--remove"]), 0)
        self.assertEqual(config.load()["bots"], {})

    def test_bots_needs_an_env_unless_removing(self):
        from contextlib import redirect_stderr
        with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            self.assertEqual(main(["config", "bots", str(self.tmp)]), 2)
        self.assertEqual(config.load()["bots"], {})

    def test_bots_non_dict_is_reset(self):
        self.path.parent.mkdir()
        self.path.write_text('{"bots": [1]}')
        self.assertEqual(config.load()["bots"], {})

    def test_longest_prefix_matches_whole_segments(self):
        a, b = self.tmp / "bots", self.tmp / "bots" / "one"
        mapping = {str(a): "work", str(b): "personal", str(self.tmp / "bo"): "x"}
        self.assertEqual(config.longest_prefix(mapping, b / "memory"), (b.resolve(), "personal"))
        self.assertEqual(config.longest_prefix(mapping, a / "two"), (a.resolve(), "work"))
        self.assertEqual(config.longest_prefix(mapping, a), (a.resolve(), "work"))
        self.assertIsNone(config.longest_prefix(mapping, self.tmp / "botsx"))


if __name__ == "__main__":
    unittest.main()
