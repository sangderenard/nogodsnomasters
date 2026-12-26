# What each crossover document must hold

Written by the main session, 2026-12-25 evening, for every session that writes one.

The owner's words: "codex is going to take over all lanes with continuation documents from all sub agents and a
coordinator's report from you with instructions to create a conversation tree matching this one and carrying on where
it left off."

The reader is a Codex agent. It has this PC's files, Git and a shell. It has none of our conversation, none of this
app's tools (session messages, plan list, next-step box), and no memory of what was tried. Write so that it can start
work from your file alone, after reading `00-coordinator.md` beside it.

1. **The task.** The brief you were given, and every later instruction from the owner, word for word and dated, with the
   ones that replaced others marked. Then what "done" looks like.
2. **State.** Every part of the brief in one table: done, half done, not started. For each: how far it got (committed,
   tests passed, merged, running in the house, or actually played), with commit, repository and branch. Parts you did
   not do are listed as not done, with the reason. Do not leave one out because it is awkward.
3. **Where things are.** Checkout folder, branch, uncommitted files, scratch folders, notes, saved test outputs, all as
   full paths. What of it is safe to merge, and what is not and why.
4. **How to work here.** The exact commands for building, testing and running your part, how long they take, and what
   good output looks like. Which Python, which environment variables, which folder.
5. **What was learned.** Dead ends and why they failed, faults found and not fixed, tests that already failed before
   your change, numbers measured and how.
6. **Next steps, in order.** Concrete enough to start: file, function, what to change, how to check it.
7. **Waiting on the owner.** Each open question, what you recommend and why. Also: what the owner has approved for your
   work, quoted, and what still needs asking.
8. **Still running.** Any process, test or remote job you started, its process id, and how to stop it.
9. **First message.** The text to paste as the opening message of the Codex conversation that takes over your lane.

Plain words, no invented names without an explanation. Never a key, token, password or cookie: say where it is kept.
Mark what you checked today and what you only remember.

**Added 19:45, for section 3 and the first message.** Codex signs in as another account (operator-codex) and cannot use our
checkout folders or our `claude/...` branches directly. The first message must therefore say: open your own checkout with
`checkout_open`, branch `codex/<lane>`, then `checkout_merge` from the `claude/...` branch (see `00-coordinator.md`, section 3).
Name our folder only as the place where uncommitted work may still lie, to be looked at and not worked in.
