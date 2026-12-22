"""pack.py and file_updates.py: what goes to a chat window, and what is let back in."""
import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
import file_updates as F  # noqa: E402
import handover as H  # noqa: E402
import pack as P  # noqa: E402


class Chat(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "brain"
        shutil.copytree(REPO / "template", self.root)
        for module, name, value in ((H, "FOLDER", self.root / "handovers"), (H, "ARCHIVE", self.root / "archive"),
                                    (P, "ROOT", self.root), (F, "DECISIONS", self.root / "memory" / "decisions.md")):
            self.addCleanup(setattr, module, name, getattr(module, name))
            setattr(module, name, value)

    def everything(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def send(self, reply, *options):
        """(exit code, what was printed) of filing a reply."""
        path = self.root.parent / "reply.txt"
        path.write_bytes(reply if isinstance(reply, bytes) else reply.encode("utf-8"))
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
            code = F.main(["website", str(path)] + list(options))
        return code, out.getvalue()

    def block(self, *lines):
        return "\n".join(("BEGIN UPDATES website",) + lines + ("END UPDATES",))

    def test_the_packed_text_holds_this_project_only(self):
        H.create("shop", "Seed shop")
        H.add("shop", "shop", "Count the seed packets", "the list is full")
        F.record_decision("shop", "Sell by post", "it is asked for")
        text = P.join(P.parts("website"))
        for wanted in ("spring planting dates", "planting-dates.txt", "plain HTML pages", "The community garden's",
                       "Check the page, not the message", "OPEN WORK, 3 ROWS"):
            self.assertIn(wanted, text)
        self.assertNotIn("BEGIN UPDATES", text)        # the form is pasted at the end of the chat
        self.assertIn("BEGIN UPDATES website", P.closing("website"))
        for other in ("seed packets", "Sell by post"):
            self.assertNotIn(other, text)

    def test_only_files_in_the_folder_can_be_included(self):
        text = P.join(P.parts("website", ["memory/check-the-page-not-the-message.md"]))
        self.assertIn("What happened: the upload tool", text)
        (self.root.parent / "private.txt").write_text("x", encoding="utf-8")
        for bad in ("../private.txt", str(self.root.parent / "private.txt"), "memory", "absent.md"):
            with self.assertRaises(H.HandoverError):
                P.parts("website", [bad])

    def test_a_good_block_is_filed_and_the_text_around_it_is_ignored(self):
        code, said = self.send("Here it is:\n```\n" + self.block(
            "ADD | Check the dates on a phone | all six dates fit the screen",
            "ADD | Print the calendar | ten copies are printed | the paper order",
            "CLOSE | 1 | the live page shows all six dates",
            "DECISION | Show dates as day and month | the year is in the page title",
            "", "RESUME | Start with the phone check.") + "\n```\nAnything else?")
        self.assertEqual(code, 0, said)
        doc = H.load("website")
        self.assertEqual([(r["no"], r["waits"]) for r in doc["rows"] if r["no"] > 3], [(4, ""), (5, "the paper order")])
        self.assertNotIn(1, [r["no"] for r in doc["rows"]])
        self.assertEqual(doc["resume"], "Start with the phone check.")
        self.assertIn("website: Show dates as day and month\n\nWhy: the year", F.DECISIONS.read_text(encoding="utf-8"))
        self.assertEqual(H.check(), [])
        self.assertIn("Show dates as day and month", P.join(P.parts("website")))        # it reaches the next chat

    def test_check_writes_nothing(self):
        before = self.everything()
        code, said = self.send(self.block("ADD | Check the dates | they fit"), "--check")
        self.assertEqual((code, self.everything()), (0, before))
        self.assertIn("nothing was written", said)

    def test_an_empty_block_and_a_repeated_block(self):
        self.assertEqual(self.send(self.block())[0], 0)
        reply = self.block("ADD | Check the dates | they fit", "DECISION | Use blue | it is readable")
        self.send(reply)
        after = self.everything()
        self.assertEqual(self.send(reply)[0], 0)
        self.assertEqual(self.everything(), after)

    def test_one_bad_line_stops_the_whole_block(self):
        good = "ADD | Check the dates | they fit"
        cases = {
            "must start with": ["- ADD | a | b", "**ADD** | a | b", "add | a | b", "RUN | del /q *", "python x.py",
                                "```", "WRITE | ../../notes.txt | text"],
            "there must be a | after": ["CLOSE 1 it works now", "ADD Check the dates | they fit"],
            "the form is": ["ADD | a", "ADD | a | ", "ADD | a | b | c | d", "CLOSE | 1", "RESUME | a | b", "ADD"],
            "not a row number": ["CLOSE | one | it works now", "CLOSE | -1 | it works now", "CLOSE | \u0661 | it works now"],
            "no open row 99": ["CLOSE | 99 | it works now"],
            "three words or more": ["CLOSE | 1 | done"],
            "limit is 25": ["ADD | " + "w " * 26 + "| b"],
            "over 60 words": ["DECISION | a | " + "w " * 61, "RESUME | " + "w " * 61],
            "repeats the example": ["ADD | what to do | what makes it done"],
            "a heading": ["RESUME | ## Index"],
            "control character": ["ADD | a\x1b[2J | b"],
            "<!--": ["RESUME | <!-- INDEX:END -->"],
        }
        before = self.everything()
        for reason, lines in cases.items():
            for line in lines:
                code, said = self.send(self.block(good, line))
                self.assertEqual(code, 2, line)
                self.assertIn(reason, said)
                self.assertIn("line 3", said)
                self.assertNotIn("\x1b", said)
        for pair in (("RESUME | a", "RESUME | b"), ("CLOSE | 1 | it works now", "CLOSE | 01 | it works now")):
            code, said = self.send(self.block(*pair))
            self.assertEqual(code, 2)
            self.assertIn("twice", said)
        self.assertEqual(self.everything(), before)

    def test_a_reply_without_one_clear_block_is_refused(self):
        good = self.block("ADD | Check the dates | they fit")
        before = self.everything()
        for bad in ("", "I updated your files.", good + "\n" + good, good.replace("END UPDATES", ""),
                    good.replace("website", "shop"), "END UPDATES\nBEGIN UPDATES website", b"\xff\xfe\x00",
                    b"caf\xe9\n" + good.encode("utf-8")):
            code, said = self.send(bad)
            self.assertEqual(code, 2, bad)
            self.assertIn("nothing was filed", said)
        self.assertEqual(self.everything(), before)

    def test_the_instructions_are_refused_if_the_model_copies_them_back(self):
        self.assertEqual(self.send(P.closing("website"))[0], 2)

    def test_a_reply_saved_by_windows_programs(self):
        reply = self.block("ADD | Visit the caf\u00e9 | they agree").replace("\n", "\r\n")
        for encoding in ("utf-8-sig", "utf-16"):
            self.assertEqual(self.send(reply.encode(encoding), "--check")[0], 0, encoding)


if __name__ == "__main__":
    unittest.main()
