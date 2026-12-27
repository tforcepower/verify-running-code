"""Three ways to run other code than the code that was tested. Everything happens in a temporary folder. Run: python3 demo.py"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "samecode.py")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as out:
        out.write(text)


def main():
    with tempfile.TemporaryDirectory() as root:
        app, old = os.path.join(root, "app"), os.path.join(root, "old_copy")
        git = lambda *w: subprocess.run(["git", "-C", app, "-c", "user.name=demo", "-c", "user.email=demo@example.com",
                                         "-c", "commit.gpgsign=false", *w], check=True, capture_output=True, text=True).stdout
        tool = lambda *w: print(subprocess.run([sys.executable, TOOL, *w], cwd=root, capture_output=True, text=True).stdout, end="")
        write(os.path.join(app, "price.py"), "TAX = 0.20\n")
        write(os.path.join(app, "main.py"), "import sys\nsys.path.append(sys.argv[1])\nimport price, samecode\n"
                                            "samecode.check_loaded('tested.json', 'app')\nprint('started with tax', price.TAX)\n")
        write(os.path.join(old, "price.py"), "TAX = 0.15\n")
        git("init", "-q")
        git("add", "-A")
        git("commit", "-q", "-m", "the tested version")
        tool("freeze", "app", "-o", "tested.json")

        print("\n1. SOMEBODY CHANGES A FILE AFTER THE TESTS, AND GIT DOES NOT SHOW IT")
        git("update-index", "--assume-unchanged", "price.py")
        write(os.path.join(app, "price.py"), "TAX = 0.02\n")
        print(f"git status says: {git('status', '--short').strip() or 'nothing to commit'}")
        tool("git", "app")

        print("\n2. THE CHECK BEFORE THE START")
        tool("verify", "app", "tested.json")
        write(os.path.join(app, "price.py"), "TAX = 0.20\n")

        print("\n3. THE FILES ARE RIGHT, BUT PYTHON LOADS AN OLD COPY FROM ANOTHER FOLDER")
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([HERE, old]), PYTHONDONTWRITEBYTECODE="1")
        start = "import sys; sys.argv = ['main.py', 'app']; sys.path.remove(''); exec(open('app/main.py').read())"
        done = subprocess.run([sys.executable, "-c", start], cwd=root, env=env, capture_output=True, text=True)
        print((done.stdout + done.stderr).strip().splitlines()[-1].replace(os.path.realpath(root), "...").replace(root, "..."))


if __name__ == "__main__":
    main()
