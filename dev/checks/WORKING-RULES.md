# Working rules

How work on this project is done. They apply to every session, and they override any default.

## Main principles

Everything is filtered through the main principles. The main principle is KISS.

## Edits

- YOU ARE NOT ALLOWED TO INTERPRET, MODIFY OR IMPROVE IN ANY SENSE BY YOURSELF, JUST SUGGEST
- **Never edit a file without an explicit go.** Do not create, modify, rename, move, or delete any file until Carl has approved that specific change. Describe the change first, naming every file and what changes in it, then wait.
  - **A question is a question.** “Can you…”, “Is it possible…”, “Would it work to…” asks for an answer. It is not permission to write anything.
  - **Discussion is not approval.** While a design is being worked out, write nothing, however settled it sounds.
  - **Approval is explicit:** Carl saying go, do it, write it, or the equivalent, after the change was described.
  - Editing during a discussion destroys work in progress and forces a reset of the whole tree. It has happened repeatedly. Writing a file is the last step, never the first.
- **Edit only the requested files.** No consistency edits to other files unasked. Report what is wrong elsewhere, and let Carl decide.
- **Stay in scope.** Documentation work means documentation only: never `NUTControl-app/`, or testing as a side effect. Do not fix what was not mentioned.

## Reporting

- **Report changes completely.** When asked what changed, list every file, including earlier ones and trivial ones, checked with `git status`, not from memory.

## Consistency checks

A consistency check is mechanical, and never a reading pass presented as complete:

1. **List.** Every statement of the files checked, numbered, one sentence or table row per line, in the scratchpad.
2. **Script checks.** Every link resolves.
3. **Report once.** One complete list of findings, each with the old text, where it belongs, and the exact fix. Nothing is written until Carl approves.
4. **Recheck.** After the approved fixes, steps 2 and 3 again.

## Architecture work

- **Don’t bring up the running application** when working on the architecture.
- **The vision document,** `What-Is-This-Good-For.md`, comes from Carl only: never drawn from TODO, plans, or code.
- **Development mode.** Retention is a production concern; don’t flag it as a gap.
- **No OCR** of evidence files in this release.

## Backlog

- **Finished TODO items are never deleted.** They move to `dev/TODO-history.md`, with the date they were finished.

## Tasks

- **A finished task moves** from `dev/tasks/todo/` to the same step folder in `dev/tasks/verify/`.
- **Only Carl moves a verified task** from `dev/tasks/verify/` to the same step folder in `dev/tasks/done/`.

## Rules

- **Never commit,** and never offer or ask to. When asked, give a commit message only.

## Commands

- **commit message** means: give a short commit message, at most 10 rows, in a code block that can be copied. The message only; see the working rules on committing.
