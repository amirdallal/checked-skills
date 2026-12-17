---
name: worktree-windows-rescue
description: "Use when a git worktree on Windows is stuck or will not go away: 'worktree won't remove', 'worktree locked', 'stuck worktree', remove fails with permission denied or file in use, a half-removed folder, prune fails, locked or stale entries, a branch 'used by worktree', OneDrive locks, cleanup of many old worktrees, or a delete that cannot follow a node_modules junction. Load this skill first, before running git worktree, prune or delete commands on the worktree. It recovers the stuck worktrees step by step, without rm -rf and without touching remote branches. Not for creating worktrees."
license: MIT
---

# Worktree rescue on Windows

`git worktree` works the same everywhere until something holds a file open. On Windows an open file cannot be
deleted, so a running dev server, a test worker, an editor, an antivirus scan or OneDrive can leave a worktree
half-removed. This skill finds which state the worktree is in, what holds it, and removes it without collateral
damage. The collateral risk that matters is a folder link (a junction or directory symbolic link, often
`node_modules`) pointing into another checkout: a delete that follows it empties that checkout too.

This skill is for Windows (Git for Windows, PowerShell). On macOS and Linux an open file does not block a delete.

## What it needs

- **worktree path** (required): the worktree that will not go away. Ask for it, or take it from the error message.
  Use its full path in every command.
- **main checkout** (optional): the repository's main working tree. `git worktree list` in any worktree of the
  repository shows it on the first line.

## Steps

The helper script is [scripts/find_links.py](scripts/find_links.py) in this skill's folder: run it by its full
path, with `python` or `py -3` (Python 3.8 or later).

### 1. Look before changing anything (reads only)

From the main checkout:

```powershell
git worktree list --porcelain                  # each worktree; "locked" or "prunable" if git thinks so
git worktree prune --dry-run --verbose          # every record prune would remove, not only this one
git -C <worktree path> rev-parse --show-toplevel # must print the worktree path itself
git -C <worktree path> status --short --ignored # changes, untracked and ignored files
git -C <worktree path> rev-parse HEAD; git -C <worktree path> branch --show-current
python <skill folder>\scripts\find_links.py <worktree path>
```

- If `--show-toplevel` prints another folder (the parent repository), the worktree is already half-removed: do
  not run any git command that changes files there, because it would act on the other repository.
- `--ignored` matters: removing a worktree deletes ignored files too, with no warning (`.env` files, local
  databases, build output someone wanted). Ask about anything that looks like data.
- An empty `branch --show-current` means a detached HEAD: note the commit, and check `git branch --contains <commit>`
  shows a branch before removing, or those commits become unreachable.
- Any `OUTSIDE` line from `find_links.py` means step 3 runs before any forced delete.

Never discard work without the user's yes.

### 2. Match the symptom

| What the user sees | Do |
|---|---|
| `fatal: '<path>' contains modified or untracked files, use --force to delete it` | Step 1's checks, then `git worktree remove --force <path>` once the user agrees |
| `fatal: cannot remove a locked working tree` | `git worktree list --porcelain` shows the lock reason. If it no longer applies, `git worktree unlock <path>` (git's own `remove -f -f` also works; unlocking is clearer) |
| `fatal: working trees containing submodules cannot be moved or removed` | Step 1's checks inside each submodule, then `git worktree remove --force <path>` |
| `error: failed to delete '<path>': Permission denied` / `Invalid argument` / `Directory not empty` | Git has usually already deleted most files and its record. Check `git worktree list`: if the worktree is no longer listed, only the folder is left: steps 3 and 4, no git command needed |
| `fatal: '<path>' is not a working tree` | Same: the record is gone, the folder remains. Steps 3 and 4 |
| `Unlink of file '<file>' failed. Should I try again? (y/n)` or `Deletion of directory ... failed` | A process holds that file. Answer `n` (or run git with `$env:GIT_ASK_YESNO='false'` so it never waits), then step 4 |
| `error: failed to delete '<path>': Filename too long` | Step 4, long paths |
| The folder is gone but `git worktree list` still shows it (marked `prunable`) | Step 5 |
| `fatal: '<branch>' is already used by worktree at '<path>'` (older git: `is already checked out at`), or `error: cannot delete branch '<branch>' used by worktree at '<path>'` (older: `Cannot delete branch ... checked out at`) | If that path still exists, the branch is genuinely checked out there: work in that worktree, or switch it to another branch (`git -C <path> switch --detach`). If the path is gone, step 5 first |
| `gh pr merge --delete-branch` merged the pull request but the local branch stayed | The branch is checked out in another worktree. Confirm the pull request is `MERGED`, remove that worktree, then delete the branch |
| The worktree or main checkout was moved or renamed by hand, or a worktree made in WSL shows as prunable on Windows (or the reverse) | `git worktree repair <path>` from the main checkout, not prune |
| Many old worktrees | [references/cleanup.md](references/cleanup.md) |

### 3. Unlink folder links that point outside, before any forced delete

```powershell
python <skill folder>\scripts\find_links.py <worktree path> --unlink
```

It removes each outside folder link entry only, never a real file or folder, and prints `target intact, N entries`
after comparing the target before and after. Never pass a link itself as the folder; the script refuses.

Whether a delete follows a junction depends on the tool and its version. Measured on one Windows 11 machine:
`git worktree remove --force` (Git 2.56) and `Remove-Item -Recurse -Force` (Windows PowerShell 5.1.22621) did not
follow a `node_modules` junction, while `cmd /c dir /s` did walk through it. `robocopy /MIR` without `/XJ` is
documented to follow junctions, and public bug reports show other tools and versions emptying targets. Unlinking
first costs nothing and makes every later step safe.

Without Python, find them with PowerShell, whose `Get-ChildItem -Recurse` does not enter junctions, and remove
each link entry with `[IO.Directory]::Delete(<full path of the link>, $false)` (`cmd /c rmdir <link>` also works;
never `rmdir /s`):

```powershell
$wt = (Resolve-Path -LiteralPath "<worktree path>").ProviderPath
Get-ChildItem -LiteralPath $wt -Recurse -Directory -Force -Attributes ReparsePoint |
  Select-Object FullName, LinkType, Target
```

### 4. Find and stop what holds the files, then delete the folder

1. **Usual holders**: a dev server or test watcher started there (Node processes often survive closing the
   terminal), an editor, a terminal whose current folder is inside, Explorer, antivirus, OneDrive.
2. **Name the process.** Processes started from that folder show it in their command line:

   ```powershell
   Get-CimInstance Win32_Process | Where-Object CommandLine -like "*<worktree folder name>*" |
     Select-Object ProcessId, Name, CommandLine
   ```

   Otherwise the user can search Resource Monitor (`resmon`, CPU tab, "Associated Handles") for the folder name.
   [references/locks.md](references/locks.md) has more, including Sysinternals `handle.exe`.
3. **Stop it, with the user's yes**: `taskkill /PID <pid> /T` (`/T` also stops the child processes a script
   runner such as npm started).
4. **Remove.** If `git worktree list` still shows the worktree, `git worktree remove <path>` (add `--force` only
   for the reasons in step 2). If not, and step 3 is done: `Remove-Item -LiteralPath <path> -Recurse -Force`.
   Never `rm -rf` from Git Bash or WSL on a Windows folder.
5. **Long paths.** Set `git config --global core.longpaths true`. If `Remove-Item` reports the path is too long,
   PowerShell 7 handles long paths; on Windows PowerShell 5.1, a full path with the `\\?\` prefix can help.
6. **OneDrive.** A repository inside a OneDrive folder fights the sync client for every file. Pause syncing,
   retry, and move repositories and worktrees to a folder OneDrive does not sync.

### 5. Clean up git's record (only this worktree's)

When the folder is gone but the record remains:

1. Read step 1's `prune --dry-run` output. If it lists only this worktree, run `git worktree prune --verbose`.
2. If it lists others (a worktree on an unplugged drive, a network share, a WSL path), do not prune: ask the user.
   Remove only this record by hand: find the folder under `$(git rev-parse --git-common-dir)/worktrees/` whose
   `gitdir` file names this worktree's path (the folder name can differ: git adds a number when names clash), and
   delete that one folder.
3. If a file in the record is held open, step 4 applies to it. A record left behind is harmless; a reboot releases
   the handle.

### 6. Confirm

`git worktree list` no longer shows it, the folder is gone, and every target `find_links.py` printed is intact.
Report what was holding the files, so the user can stop it next time.

## What it never does

- Force-deletes a folder before unlinking the folder links in it that point outside.
- Discards uncommitted or ignored work, or stops a process, without the user's yes.
- Deletes a branch that is not merged, or any remote branch.
- Prunes other worktrees' records, or hand-edits the gitdir files in `.git/worktrees/`.
- Deletes with `rm -rf` from Git Bash or WSL, or runs `git gc`, `git clean -fdx` or a reboot on its own initiative.

## Output

A short report: the worktree, the state it was in, what held it (if found), each command run and its result, the
links unlinked with their targets intact, and anything left (a record that clears at reboot). An example is in
[examples/locked-dev-server.md](examples/locked-dev-server.md).
