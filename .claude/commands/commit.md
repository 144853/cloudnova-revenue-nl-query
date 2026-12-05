---
description: Commit the current work as small, honest commits — never pushes
argument-hint: "[what this change is about]"
allowed-tools: Read, Bash(git status), Bash(git diff:*), Bash(git log:*), Bash(git add:*), Bash(git commit:*), Bash(python -m pytest:*), Bash(python -m evals.run:*)
---
Commit what is in the working tree. Context: $ARGUMENTS

1. `git status` and `git diff` — read the whole diff before staging anything.
2. Run `python -m pytest -q` and `python -m evals.run --skip-nl`. If anything fails, stop and
   report; do not commit a red tree unless I say so, and then say so in the message.
3. Split into logical commits where the diff covers more than one thing. A spec change and the
   code that implements it belong together; unrelated doc fixes do not ride along.
4. Stage by path — never `git add -A` blindly. Do not stage `.env`, `build/`, `.venv/`, or
   anything that looks like a credential. If an untracked file is not obviously part of the
   change, ask.
5. Message: one line saying what changed and why it matters, in plain words; a short body if
   the reason is not obvious. Describe the change, not the session. Follow the existing style in
   `git log`.
6. Show `git log --oneline -5` afterwards.

Do not push, create a remote, amend published commits, or rewrite history. The history is part
of the submission and should reflect how the build actually went.
