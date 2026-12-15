# Cleaning up many old worktrees

Worktrees pile up when each task gets its own and nothing removes them. Clean up in this order, and show the user
the list before removing anything.

1. **List them with their branches:** `git worktree list --porcelain`.
2. **Find which are merged.** For each branch, `git branch --merged <main branch>`. A squash merge does not show
   there: for a pull-request branch, `gh pr view <branch> --json state,headRefOid` must say `MERGED`, and its
   `headRefOid` must equal `git rev-parse <branch>`. If the local branch has commits after the merged head (a
   reused branch name), it is not merged.
3. **Check each for work:** `git -C <path> status --short --ignored`, and a detached HEAD's commit with
   `git branch --contains <commit>`. Anything there stays until the user decides.
4. **Show the list:** path, branch, merged or not, clean or not. Remove only what the user approves.
5. **For each approved one:** `python <skill folder>\scripts\find_links.py <path> --unlink`, then
   `git worktree remove <path>`, then `git branch -d <branch>` (`-D` only when step 2 proved the squash merge).
6. **Finish:** `git worktree prune --dry-run --verbose`; prune only if it lists nothing the user wants to keep.
   Then `git worktree list` to confirm.

To stop the pile-up: create worktrees outside synced folders, in one parent folder, and remove each one when its
branch merges. A worktree that must stay can be protected with `git worktree lock --reason "<why>" <path>`.
