# File locks on Windows: details

## Why a delete fails on Windows and not elsewhere

Windows opens files without delete-sharing by default, so while any process has a file open, the file and every
folder above it cannot be deleted. Linux and macOS remove the name and let the open file live on. A worktree is
full of files that tools keep open: the dev server's build output, test runner caches, the editor's index, the
language server's database.

`git worktree remove` deletes what it can before it hits the held file. So after a failure, most files and often
git's own record are already gone, and only a folder with the held files remains. Check `git worktree list` before
retrying: a retry on a worktree git no longer knows fails with `is not a working tree`.

## Holders, and how to stop each one

| Holder | How to tell | What to do (ask first) |
|---|---|---|
| Dev server or test watcher | Its command line contains the worktree folder (the `Get-CimInstance Win32_Process` query in the skill) | Stop it from its own terminal (Ctrl+C), or `taskkill /PID <pid> /T` |
| Editor or IDE | The folder is open in it | Close the folder in the editor |
| Terminal | A shell's current folder is inside the worktree | `cd` out of it, or close that terminal |
| Explorer | A window shows the folder, or its preview pane has a file open | Close the window |
| Antivirus | Fails for a few seconds, then works on retry | Retry after a pause; ask the user's admin about excluding the development folder |
| Search indexer | Same as antivirus, on new files | Exclude the development folder in Indexing Options |
| OneDrive or another sync client | The folder is under the sync root; the tray icon shows syncing | Pause syncing, retry, then move repositories outside the sync root |

## Naming the exact process

- **Command line search** (no install, no elevation): the `Get-CimInstance Win32_Process` query in step 4 of the
  skill. It finds processes started from the folder, not editors that merely opened a file there.
- **Resource Monitor** (`resmon`): CPU tab, "Associated Handles", search for the folder name. It is a window, so the
  user runs it and reads out the process and PID.
- **Sysinternals `handle.exe <path>`**: exact, but on first run it shows a licence dialog (accepting it, or passing
  `-accepteula`, is the user's decision), and it sees other users' and system processes only from an elevated
  shell. Suggest it; let the user run it.

`Stop-Process` stops one process; a script runner such as npm leaves its child `node` running. `taskkill /PID <pid>
/T` stops the whole tree.

## Read-only files

Git writes pack files and some objects read-only. `Remove-Item -Force` and `git worktree remove` handle that.
`attrib -r <path>\* /s` clears the flag for other tools.

## OneDrive placeholders

Files in a OneDrive folder can be cloud placeholders (reparse points that are not links). They are real content and
`find_links.py` walks them normally. Windows PowerShell 5.1's `Remove-Item -Recurse` can fail on placeholder folders;
pausing sync, or removing the repository from the sync root first, avoids it.

## Long paths

Paths past 260 characters fail with tools that do not opt in to long paths. Git needs `core.longpaths true`.
PowerShell 7 supports long paths. Windows' own long-path setting (`LongPathsEnabled`) is system policy: leave it to
the user.

## What a reboot does

A reboot releases every handle. When nothing else works, the user can reboot and then run steps 3 and 4 of the
skill before starting any dev tools. Suggest it; never start one.
