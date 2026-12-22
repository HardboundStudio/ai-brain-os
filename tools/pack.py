#!/usr/bin/env python3
"""Pack what a chat window needs to know about one project into a single text to paste.

A chat window cannot open your files. This puts the parts it needs into one text file to paste at
the start of a chat. The instructions for updates are a second, short text to paste at the end,
because a model follows a form better when it has just read it.

    python tools/pack.py website                    writes packed/website.txt and prints its size
    python tools/pack.py website --include memory/check-the-page-not-the-message.md
    python tools/pack.py website --closing          prints the text to paste at the end

The text holds who you are, your priorities, the lesson lines, the last decisions of this project
and its open work. Read it before you paste it into a website: everything in it goes there.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import handover as H  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DECISIONS = 5           # how many of the project's newest decisions go in

OPENING = """These are my notes for the project "%s", copied from files on my computer.
You cannot open those files. If you need one that is named here, ask me to paste it."""

CLOSING = """We are finished for now. You cannot change my files, so I will file your updates for you. Answer
now with one block in exactly this form and nothing else:

BEGIN UPDATES %(project)s
ADD | what to do | what makes it done
CLOSE | row number | what was done and how we know
DECISION | what was decided | why
RESUME | where to start next time
END UPDATES

Rules for the block:
- The four lines in the middle are examples of the four kinds. Write one line for each update, as
  many of a kind as you need, and leave out the kinds you do not need. RESUME is used once at most.
- Report only what we did or agreed in this chat. CLOSE a row only when I said it is finished.
- ADD takes up to %(task)d words for what to do and %(done)d for what makes it done. If the work cannot
  start yet, add another | and up to %(waits)d words for what it waits on.
- CLOSE takes the number of an open row above, then at least three words.
- Put | after the first word and between the parts, as in the form above. A line without it is
  refused. Use | for nothing else.
- Each update stays on one line, with no bullets, bold or quotes.
- If nothing changed, write only the first and the last line."""

START = """Start now: tell me in one line how many open rows you see and which one you would do first."""


def read(name):
    path = ROOT / name
    return path.read_text(encoding="utf-8").strip() if path.is_file() else ""


def about(name):
    """What AGENTS.md says the project is: the second cell of its row in the table."""
    for line in read("AGENTS.md").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) > 1 and cells[0] == name:
            return cells[1]
    return ""


def decisions(name):
    entries = re.split(r"(?m)^(?=## )", read("memory/decisions.md"))
    mine = [e.strip() for e in entries if re.match(r"## \S+ %s:" % re.escape(name), e)]
    return "\n\n".join(mine[-DECISIONS:])


def closing(name):
    return CLOSING % {"project": name, "task": H.TASK_WORDS, "done": H.DONE_WORDS, "waits": H.WAITS_WORDS}


def parts(name, include=()):
    """[(title, text)] in the order they are pasted. Parts with no text are left out."""
    name = H.project(name)
    doc = H.load(name)
    rows = [r["no"] for r in doc["rows"]]
    lessons = [line for line in read("memory/MEMORY.md").splitlines() if line.startswith("- ")]
    found = [("PROJECT", (OPENING % name + "\n" + about(name)).strip()),
             ("WHO I AM", read("memory/identity.md")),
             ("PRIORITIES", read("memory/priorities.md")),
             ("LESSONS", "\n".join(lessons)),
             ("DECISIONS", decisions(name)),
             ("WHERE WORK STOPPED", doc["resume"]),
             ("OPEN WORK, %d ROWS" % len(rows), H.show(name, rows) if rows else "No open rows.")]
    for extra in include:
        path = (ROOT / extra).resolve()
        if ROOT not in path.parents or not path.is_file():
            raise H.HandoverError("%s is not a file in this folder" % extra)
        found.append(("FILE " + path.relative_to(ROOT).as_posix(), path.read_text(encoding="utf-8").strip()))
    found.append(("START", START))
    return [(title, text) for title, text in found if text]


def join(found):
    return "\n\n".join("===== %s =====\n\n%s" % part for part in found) + "\n"


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Pack one project into a single text for a chat window.")
    parser.add_argument("project")
    parser.add_argument("--include", action="append", default=[], metavar="FILE",
                        help="also pack this file from the folder; may be given more than once")
    parser.add_argument("--closing", action="store_true", help="print the text to paste at the end of the chat")
    a = parser.parse_args(argv)
    try:
        name = H.project(a.project)
        if a.closing:
            H.load(name)
            print(closing(name))
            return 0
        found = parts(name, a.include)
    except (H.HandoverError, UnicodeDecodeError) as error:
        print("REFUSED: %s" % error, file=sys.stderr)
        return 2
    text = join(found)
    out = ROOT / "packed" / (name + ".txt")
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(text.encode("utf-8"))
    for title, body in found:
        print("%8s  %s" % (format(len(body), ","), title))
    print("%8s  characters in all, in %s" % (format(len(text), ","), out.relative_to(ROOT).as_posix()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
