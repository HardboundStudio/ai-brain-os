# AI brain for any LLM: a small AI operating system (AI OS)

People call a setup like this a second brain or an AI operating system (AI OS). It is a folder of plain files that gives a language model a memory of who you are, what you are working on, what you decided and what is still open. An agent that can open files works in the folder directly, and for a plain chat window one command packs a project into a text you paste and another files the updates the model sends back.

It is for people who use more than one model or tool and are tired of explaining the same things to each of them. You need Python 3.9 or later. There is nothing else to install.

If you use Claude Code, see [claude-code-brain-ai-os](https://github.com/HardboundStudio/claude-code-brain-ai-os), which has the same layout and adds two hooks.

## Quick start for an agent that can open files

This is for Codex, Copilot CLI and other tools that can read and write files and run commands. On macOS and Linux, type `python3` where these steps say `python`.

1. Download or clone this repository and open a terminal in it.
2. Make your own folder: `python tools/new_folder.py ../my-brain`
3. In the new folder, replace the example lines in `memory/identity.md` and `memory/priorities.md` with your own, and put your projects in the table in `AGENTS.md`.
4. In the new folder, make a handover file for each project: `python tools/handover.py create my-project --name "My project"`. Then delete the example, `handovers/handover-website.md`.
5. Start your agent in the new folder and ask "What is open on my-project?"

`AGENTS.md` is the entry file. The table shows what each tool's own documentation said about it on 22 December 2026. It comes from those pages, and we have not run the folder in each tool.

| Tool | What its documentation says |
|---|---|
| Codex | It reads `AGENTS.md` in each folder from the project root down to the one you start in. If it finds no project root, it checks only the current folder. An `AGENTS.override.md` in a folder is used in place of that folder's `AGENTS.md`. ([page](https://learn.chatgpt.com/docs/agent-configuration/agents-md)) |
| Grok Build, [formerly Cursor](https://cursor.com/) | It picks up an `AGENTS.md` in the project root automatically. ([Agents Window](https://docs.grok.com/build/agents-window/help/customization/rules), [Terminal UI](https://docs.grok.com/build/features/project-rules)) |
| GitHub Copilot CLI | It finds `AGENTS.md` in the repository root, the current folder and the folders between them. ([page](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions)) Other Copilot products differ by editor and feature. ([list](https://docs.github.com/en/copilot/reference/custom-instructions-support)) |
| OpenCode | It loads its global file and then each `AGENTS.md` from the current folder up toward your home folder. For a folder outside your home folder, it stops at the project root. ([page](https://opencode.ai/docs/instructions/)) |
| Antigravity | It loads `AGENTS.md` from the folder you work in and its parent folders, up to the repository root. ([page](https://antigravity.google/docs/rules/)) |
| Gemini CLI | It reads `GEMINI.md` by default. To make it read `AGENTS.md`, put `{"context": {"fileName": ["AGENTS.md"]}}` in `.gemini/settings.json` in your folder. ([page](https://geminicli.com/docs/cli/gemini-md/)) Its [home page](https://geminicli.com/) says Antigravity is replacing it. |

If your tool is not listed, tell it "Read AGENTS.md and follow it" at the start of a session.

## Quick start for a chat window

This is for any chat website, and for a local model in a program such as Ollama or LM Studio. The model needs no access to your files.

1. Make your folder with steps 1 to 4 above, and open a terminal in it.
2. Pack one project: `python tools/pack.py my-project`. It writes `packed/my-project.txt` and prints how many characters each part has.
3. Read that file, paste all of it into a new chat, and work as usual. The model should begin by saying how many open rows it sees.
4. When you finish, run `python tools/pack.py my-project --closing` and paste what it prints into the same chat. Save the model's answer in your folder as `reply.txt`.
5. Run `python tools/file_updates.py my-project reply.txt --check` and read what it would file. If it refuses the reply, paste the reasons into the chat and ask for the block again. When it looks right, run it without `--check` to file it.

To try this with the example first, use `website` as the project before you delete it.

To check the tools on your computer, run `python -m unittest discover tests` in this repository.

## What the chat model sends back

The closing text asks for this form:

```
BEGIN UPDATES website
ADD | Check the calendar page on a phone | all six dates fit the screen
CLOSE | 1 | the live page shows all six dates
DECISION | Show dates as day and month | the year is in the page title
RESUME | Start with the phone check
END UPDATES
```

`file_updates.py` reads the block and ignores the text around it. If one line is wrong, it files nothing and prints each wrong line with the reason:

```
REFUSED, nothing was filed:
  line 3: there is no open row 9
    CLOSE | 9 | the live page shows all six dates
Paste these reasons into the chat and ask for the block again, or correct the lines yourself.
```

It treats the reply as text and does not run any of it. The reply cannot name a file to write to. New and closed rows go to the project's handover file, decisions go to `memory/decisions.md`, and closed rows are kept in `archive/`.

To pack one more file from your folder, add `--include memory/some-lesson.md`.

## What is in your folder

```
my-brain/
  AGENTS.md              the entry file, which says where everything is
  memory/
    identity.md          who you are and how you want to be answered
    MEMORY.md            one line per lesson learned
    <lesson>.md          one lesson in full, opened when its line fits the work
    priorities.md        what matters this week
    decisions.md         what was decided and why, newest at the end
  handovers/
    handover-<project>.md   the open work of one project
  archive/               finished work, made when you close your first row
  packed/                texts to paste, made by pack.py
  tools/
    handover.py          adds, shows, changes and closes open work
    safe_edit.py         changes any other shared file
    pack.py              packs one project for a chat window
    file_updates.py      checks and files what the chat model sent back
```

Each fact has one home. The other files give its path and do not repeat it, so an old copy cannot disagree with the new one.

## How work passes between sessions

The handover file keeps what the next session needs, which is the list of open tasks and what would make each one done. You and your agent use the same commands:

```
python tools/handover.py index website
python tools/handover.py show website 1
python tools/handover.py add website --from newsletter --task "Add a sign-up link to the footer" --done "the link opens the sign-up page"
python tools/handover.py close website 1 --result "all six dates show on the live page"
python tools/handover.py sent newsletter
```

When one project needs something from another, it adds a row to the other project's file. The project that does the work closes the row, and `sent` shows the asking project what is still open. The limits, such as 25 words for a task, are at the top of `tools/handover.py` if you want to change them.

## How several writers share the files

Two sessions can each read a file, change their own copy and save it. The second save removes the first one's change, and no error appears. `safe_edit.py` makes each writer wait its turn, checks before saving that the file is still the one it read, and replaces the file in one step. `handover.py` and `file_updates.py` save through the same code.

```
python tools/safe_edit.py append memory/decisions.md --text "..."
python tools/safe_edit.py replace memory/priorities.md --old "..." --new "..."
```

## Limits

- The packed text holds your identity file, your priorities, your lesson lines and the project's decisions and open work. When you paste it into a website, that company receives it.
- `file_updates.py` checks the form of an update. It cannot tell whether the update is true, so read the lines before you file them.
- A model can take in only so much text at once. If the packed text is longer than that, the model may miss part of it without saying so. Ollama, for example, sets a [context length](https://docs.ollama.com/context-length) that depends on your graphics memory, and you can raise it in its settings.
- A small model may not keep to the form, for example by leaving out the `|` marks. You can ask it again or correct the lines in `reply.txt` yourself.
- `AGENTS.md` is guidance. An agent can ignore it, and nothing in this folder enforces it.
- The lock works between programs that use these tools. An editor, or an agent's own edit tool, does not wait for it.
- The lock works on one computer. If a sync service copies the folder to a second computer, use it from one at a time.
- These files are plain text that anyone with access to the folder can read. If you put the folder in a repository, make it a private one.

## Licence

MIT. See [LICENSE](LICENSE).

Made by [Hardbound Studio](https://hardboundstudio.com/?utm_source=github&utm_medium=readme&utm_campaign=ai-brain-os), private apps bought once.
