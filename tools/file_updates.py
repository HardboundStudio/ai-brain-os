#!/usr/bin/env python3
"""Check the update block a chat model returned, then file it.

    python tools/file_updates.py website reply.txt --check      say what would be filed, write nothing
    python tools/file_updates.py website reply.txt              file it

Give "-" as the file to read the reply from standard input. pack.py tells the model the form:

    BEGIN UPDATES website
    ADD | what to do | what makes it done
    ADD | what to do | what makes it done | what it waits on
    CLOSE | 2 | what was done and how we know
    DECISION | what was decided | why
    RESUME | where to start next time
    END UPDATES

Text around the block is ignored. If one line in the block is wrong, nothing is filed, and each
wrong line is printed with the reason. The reply is only ever treated as text: no part of it is
run, and it cannot choose a file. Updates go to this project's handover file, memory/decisions.md
and archive/, through safe_edit.py. The check covers the form. Whether an update is true is for
you to judge.
"""
import argparse
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import handover as H  # noqa: E402
from safe_edit import SafeEditError, append, turn  # noqa: E402

DECISIONS = H.ROOT / "memory" / "decisions.md"
LONG_WORDS = 60         # limit for a result, a decision, a reason and a resume note

PARTS = {"ADD": (2, 3), "CLOSE": (2,), "DECISION": (2,), "RESUME": (1,)}
FORM = {"ADD": "ADD | what to do | what makes it done",
        "CLOSE": "CLOSE | row number | what was done and how we know",
        "DECISION": "DECISION | what was decided | why",
        "RESUME": "RESUME | where to start next time"}
EXAMPLES = {part.strip() for line in FORM.values() for part in line.split("|")[1:]}


class BadReply(Exception):
    """The reply cannot be filed. Holds one sentence per problem."""


def decode(data):
    """Text of a saved reply. Windows PowerShell saves redirected output as UTF-16."""
    try:
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            return data.decode("utf-16")
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise BadReply(["the file is not UTF-8 text. Save it again as UTF-8"]) from None


def visible(text):
    """The start of a line, safe to print: a control character could change the terminal."""
    return "".join(c if c.isprintable() else "?" for c in text)[:100]


def block(text, name):
    """[(line number, line)] between the two markers."""
    lines = [line.strip() for line in text.replace("\r\n", "\n").split("\n")]
    begins = [i for i, line in enumerate(lines) if line.startswith("BEGIN UPDATES")]
    ends = [i for i, line in enumerate(lines) if line == "END UPDATES"]
    if len(begins) != 1 or len(ends) != 1:
        raise BadReply(["the reply must hold one line that starts BEGIN UPDATES and one line END UPDATES. "
                        "It has %d and %d" % (len(begins), len(ends))])
    if ends[0] < begins[0]:
        raise BadReply(["END UPDATES comes before BEGIN UPDATES"])
    if lines[begins[0]] != "BEGIN UPDATES " + name:
        raise BadReply(["line %d is '%s' and should be 'BEGIN UPDATES %s'"
                        % (begins[0] + 1, visible(lines[begins[0]]), name)])
    return [(i + 1, lines[i]) for i in range(begins[0] + 1, ends[0]) if lines[i]]


def one(line):
    """(kind, fields) of one line. Raises HandoverError with the reason if it is wrong."""
    if any(ord(c) < 32 or 127 <= ord(c) < 160 for c in line.replace("\t", " ")):
        raise H.HandoverError("it holds a control character")
    if "<!--" in line:
        raise H.HandoverError("it holds '<!--', which the handover file uses for itself")
    kind, *fields = [H.cell(part) for part in line.split("|")]
    first = kind.split(" ")[0]
    if first in PARTS and kind != first:
        raise H.HandoverError("there must be a | after %s. The form is '%s'" % (first, FORM[first]))
    if kind not in PARTS:
        raise H.HandoverError("a line must start with ADD, CLOSE, DECISION or RESUME and then |")
    if len(fields) not in PARTS[kind] or not all(fields):
        raise H.HandoverError("the form is '%s', with no empty part and no other |" % FORM[kind])
    if EXAMPLES & set(fields):
        raise H.HandoverError("it repeats the example text")
    if kind == "ADD":
        H.clean_row(*fields)
    elif kind == "CLOSE":
        if not re.fullmatch(r"[0-9]{1,6}", fields[0]):
            raise H.HandoverError("'%s' is not a row number" % visible(fields[0]))
        H.clean_result(fields[1])
    elif kind == "RESUME":
        H.clean_resume(fields[0])
    if kind != "ADD" and any(len(f.split()) > LONG_WORDS for f in fields):
        raise H.HandoverError("a part is over %d words" % LONG_WORDS)
    return kind, fields


def read_updates(text, name):
    """[(kind, fields)], checked against the open rows. Raises BadReply with every problem found."""
    doc, found, wrong, used = H.load(name), [], [], set()
    for number, line in block(text, name):
        try:
            kind, fields = one(line)
            once = kind if kind == "RESUME" else (kind, int(fields[0])) if kind == "CLOSE" else None
            if once in used:
                raise H.HandoverError("%s is there twice" % (kind if kind == "RESUME" else "this row number"))
            if once:
                used.add(once)
            if kind == "CLOSE":
                H.find_row(doc, fields[0])
            found.append((kind, fields))
        except H.HandoverError as error:
            wrong.append("line %d: %s\n    %s" % (number, error, visible(line)))
    if wrong:
        raise BadReply(wrong)
    return found


def record_decision(name, what, why):
    heading = "%s: %s" % (name, what)
    old = DECISIONS.read_text(encoding="utf-8") if DECISIONS.is_file() else ""
    if re.search(r"(?m)^## \S+ %s$" % re.escape(heading), old):
        return "already in memory/decisions.md"
    append(DECISIONS, "\n## %s %s\n\nWhy: %s\n" % (datetime.date.today().isoformat(), heading, why))
    return "added to memory/decisions.md"


def put(name, kind, fields):
    """File one checked update and say where it went."""
    if kind == "ADD":
        return "row %d" % H.add(name, name, *fields)
    if kind == "CLOSE":
        return "moved to archive/" + H.close(name, int(fields[0]), fields[1]).name
    if kind == "DECISION":
        return record_decision(name, *fields)
    H.set_resume(name, fields[0])
    return "resume note replaced"


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Check the update block a chat model returned, then file it.")
    parser.add_argument("project")
    parser.add_argument("reply", help="the saved reply, or - for standard input")
    parser.add_argument("--check", action="store_true", help="say what would be filed and write nothing")
    a = parser.parse_args(argv)
    filed = 0
    try:
        name = H.project(a.project)
        text = decode(sys.stdin.buffer.read() if a.reply == "-" else Path(a.reply).read_bytes())
        # Both files are held from the check to the last write, so the rows that were checked are
        # the rows that change.
        with turn(H.path_for(name)), turn(DECISIONS):
            updates = read_updates(text, name)
            for kind, fields in updates:
                print("%s | %s" % (kind, " | ".join(fields)))
                if not a.check:
                    print("    %s" % put(name, kind, fields))
                    filed += 1
    except BadReply as error:
        print("REFUSED, nothing was filed:\n  %s\nPaste these reasons into the chat and ask for the block again, or correct the lines yourself."
              % "\n  ".join(error.args[0]), file=sys.stderr)
        return 2
    except (H.HandoverError, SafeEditError, OSError) as error:
        print("REFUSED: %s. Updates filed before this: %d" % (str(error).rstrip("."), filed), file=sys.stderr)
        return 2
    print("%d update(s) %s" % (len(updates), "are in the right form; nothing was written" if a.check else "filed"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
