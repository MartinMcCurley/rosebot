---
name: commit-and-sync-work
description: Preserve a dirty Git workspace, group all requested changes into logical commits, integrate the work branch, and sync main with its remote. Use for requests to commit all ongoing work and bring branches up to date without losing WIP.
---

# Commit and sync work

Carry the user's existing authorization through review, commits, integration and verification. Do not ask again for actions already requested. A request to commit alone does not authorize pushing, publishing or merging unrelated branches.

## Establish the scope

Inspect the repository instructions, status (including staged, unstaged and untracked files), branch tracking, remotes, worktrees, stashes and recent commits. Fetch the relevant remote before deciding how to integrate. Do not assume an archival remote is another source to merge.

For Rosebot, the normal repository is `C:/projects/rosebot`, `origin` is `MartinMcCurley/rosebot`, the integration branch is `work`, and the published branch is `main`. Verify these facts each time. The `fmopp` remote is historical; do not merge it merely because it exists. If explicitly asked to merge into work and no such branch exists, create it from the current main without moving or discarding local changes.

## Preserve and review

Run [scripts/backup_worktree.py](scripts/backup_worktree.py) from the repository, with an external destination if appropriate. It captures non-ignored working files, staged patch, deleted paths and Git refs. It does not remove, stash, reset or switch anything. Ignored local data remains where it is; back up specifically relevant ignored data separately if an upcoming operation would touch it.

Review tracked deletions, moves, generated files, large binaries and potential credentials before staging. “All work” includes earlier work in the same repository; do not silently omit it just because this turn did not produce it. Respect established ignores rather than force-adding third-party installations, licence keys, memory snapshots, databases or runtime logs. Keep useful source, research evidence and configuration already intended for the repo.

Choose coherent commits by behavior or subsystem. Keep tightly coupled code together. Stage explicit paths, inspect `git diff --cached --stat` and the actual diff, then commit with a concrete imperative subject. Do not rewrite pre-existing staged work unnoticed. When an existing staged split matters, preserve it or explain the regrouping supported by the user's commit-all request.

Run the repository's relevant checks and document actual results. For Rosebot the baseline is `python -m unittest discover -s agent -p 'test_*.py'`, JavaScript checks, and the relevant `.cjs` tests. UI changes also need rendered interaction checks. Preserve and report unresolved failures; never hide them just to obtain a clean status.

## Integrate without losing work

Use ordinary merges or fast-forwards. Never use `reset --hard`, `clean`, forced checkout, branch deletion, history rewriting or force-push to make synchronization easier. Do not remove stashes or other worktrees. Merge only the branches in the requested scope. If a checked-out branch belongs to another worktree, inspect it and preserve that worktree rather than overriding its lock.

If main has advanced, merge its fetched head into the work branch and resolve conflicts by retaining both intended behaviors. Run affected checks after resolution. With a clean, verified work branch, fast-forward main when possible; otherwise make a normal merge. Push only when publishing/synchronizing is authorized. On a non-fast-forward rejection, fetch and inspect the new history; never force the push. Stop for a concrete ambiguity only when it cannot be resolved from the work and instructions.

Finally fetch again and verify ancestry, local/remote SHAs, clean status and that all requested commits are reachable from main. Report commit groups, branch heads, tests, backup location and any remaining work. A clean tree alone does not prove that remote main is current.
