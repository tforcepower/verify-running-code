import contextlib
import io
import os
import subprocess
import sys
import tempfile
import types
import unittest

import samecode


class Folder(unittest.TestCase):
    def setUp(self):
        place = tempfile.TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.root, self.app = place.name, os.path.join(place.name, "app")
        self.write("a.py", "A = 1\n")
        self.write("part/__init__.py", "")
        self.write("part/b.py", "B = 1\n")
        self.manifest = os.path.join(self.root, "tested.json")
        self.assertEqual(self.say("freeze", self.app, "-o", self.manifest)[0], 0)

    def write(self, name, text):
        path = os.path.join(self.app, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as out:
            out.write(text)
        return path

    def say(self, *words):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            return samecode.main(list(words)), out.getvalue()


class Verify(Folder):
    def test_the_same(self):
        self.assertEqual(self.say("verify", self.app, self.manifest), (0, "the same\n"))

    def test_changed_missing_and_new(self):
        self.write("a.py", "A = 2\n")
        os.unlink(os.path.join(self.app, "part/b.py"))
        self.write("c.py", "")
        code, text = self.say("verify", self.app, self.manifest)
        self.assertEqual((code, [line.split() for line in text.splitlines()[:3]]), (1, [["CHANGED", "a.py"], ["MISSING", "part/b.py"], ["NEW", "c.py"]]))

    def test_the_cache_of_python_does_not_count(self):
        self.write("__pycache__/a.cpython-313.pyc", "x")
        self.assertEqual(self.say("verify", self.app, self.manifest)[0], 0)

    def test_a_manifest_is_never_written_over(self):
        with self.assertRaises(FileExistsError):
            self.say("freeze", self.app, "-o", self.manifest)


class Loaded(Folder):
    def module(self, name, path):
        made = types.ModuleType(name)
        made.__file__ = path
        return {name: made}

    def test_the_right_file(self):
        samecode.check_loaded(self.manifest, self.app, self.module("part.b", os.path.join(self.app, "part/b.py")))

    def test_another_copy(self):
        other = os.path.join(self.root, "a.py")
        with open(other, "w", encoding="utf-8") as out:
            out.write("A = 1\n")
        with self.assertRaisesRegex(RuntimeError, "another place"):
            samecode.check_loaded(self.manifest, self.app, self.module("a", other))

    def test_a_changed_file(self):
        with self.assertRaisesRegex(RuntimeError, "a.py is not the tested file"):
            samecode.check_loaded(self.manifest, self.app, self.module("a", self.write("a.py", "A = 9\n")))


class Git(Folder):
    def git(self, *words):
        subprocess.run(["git", "-C", self.app, "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *words],
                       check=True, capture_output=True)

    def test_what_git_status_hides(self):
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        self.assertEqual(self.say("git", self.app)[0], 0)
        self.git("update-index", "--assume-unchanged", "a.py")
        self.git("update-index", "--skip-worktree", "part/b.py")
        self.write("a.py", "A = 3\n")
        self.write("part/b.py", "B = 3\n")
        self.write("new.py", "")
        code, text = self.say("git", self.app)
        self.assertEqual((code, text.count("hidden from git status"), "NOT IN GIT" in text), (1, 2, True))

    def test_no_repository(self):
        self.assertEqual(self.say("git", self.app)[0], 2)


class Demo(unittest.TestCase):
    def test_the_demo(self):
        done = subprocess.run([sys.executable, "demo.py"], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("git status says: nothing to commit", done.stdout)
        self.assertIn("was loaded from another place", done.stdout)


if __name__ == "__main__":
    unittest.main()
