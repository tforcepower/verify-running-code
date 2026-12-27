# verify-running-code

The tests were green. Is that the code that is running now? Three checks that compare the bytes and not the promises.

## The problem

Between "all tests pass" and "it runs" much can happen: a quick repair on the server, an agent that touches one more file, an old copy that Python finds first. And `git status` does not see everything.

It happened to me: the last commit held older versions of seven files. The program ran with the newer ones, and the record of a run would have named that commit.

## See it happen

```
$ python3 demo.py
2 files written down in tested.json

1. SOMEBODY CHANGES A FILE AFTER THE TESTS, AND GIT DOES NOT SHOW IT
git status says: nothing to commit
CHANGED (hidden from git status) price.py
NOT THE SAME: 1 file

2. THE CHECK BEFORE THE START
CHANGED                          price.py
NOT THE SAME: 1 file

3. THE FILES ARE RIGHT, BUT PYTHON LOADS AN OLD COPY FROM ANOTHER FOLDER
RuntimeError: this is not the code that was tested: price.py was loaded from another place: .../old_copy/price.py
```

## Use it

```
python3 samecode.py freeze app -o tested.json      # right after the tests
python3 samecode.py verify app tested.json         # right before the start
python3 samecode.py git    app                     # does the last commit hold what lies on the disk?
```

And inside your program, after its imports:

```python
import samecode
samecode.check_loaded("tested.json", "app")
```

It raises an error when Python has loaded a changed file, or the right file from the wrong place.

`git status` shows nothing for files that are marked with `git update-index --assume-unchanged` or `--skip-worktree`. These marks are set to keep a local setting quiet, and then they are forgotten. `samecode.py git` reads both sides and compares.

## Files

| File | What it is |
|---|---|
| `samecode.py` | The tool, one file; copy it beside your program |
| `demo.py`, `test_samecode.py` | The three scenes, and the tests |

Python 3.9 or newer, git for the third command, no other packages. A manifest is never written over. Tests: `python3 -m unittest`

## Limits

- It protects against accidents. Somebody who can change your program can change the manifest too; for that you need signatures.
- It looks at the files of your program and not at the packages that you installed. Pin those with a lock file.
- `check_loaded` sees what was imported up to that moment.

## Who wrote it

Thomas Lee, United Kingdom, with the help of AI tools. I build software with AI coding agents and write down what goes wrong on the way. Videos: YouTube, [@tomforce](https://www.youtube.com/@tomforce). More small tools from the same work: [github.com/tforcepower](https://github.com/tforcepower?tab=repositories).

MIT licence.
