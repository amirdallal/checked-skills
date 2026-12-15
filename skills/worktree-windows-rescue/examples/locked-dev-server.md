# Example: a half-removed worktree held by a dev server, with a node_modules junction

## Input

> `git worktree remove ..\shop-fix-cart` failed with "error: failed to delete ... Invalid argument", and now it
> says "is not a working tree". The folder is still there. I already closed VS Code.

The main checkout is `shop`; the worktree `shop-fix-cart` sat beside it in the same parent folder.

## What the skill does

1. Reads first, from the main checkout:

   ```text
   > git worktree list
   <parent>/shop   1a2b3c4 [main]

   > git -C ..\shop-fix-cart rev-parse --show-toplevel
   fatal: not a git repository (or any of the parent directories): .git

   > python <skill folder>\scripts\find_links.py <parent>\shop-fix-cart
   OUTSIDE  <parent>\shop-fix-cart\node_modules -> <parent>\shop\node_modules
   find_links: 1 folder link(s) pointing outside, 0 pointing inside <parent>\shop-fix-cart
   ```

   Git's record is already gone (the first remove deleted it with most files), so only the folder is left, and no
   git command is needed. Its `node_modules` is a junction into the main checkout: a delete that followed it would
   empty `shop\node_modules`.
2. Unlinks it: `find_links.py <parent>\shop-fix-cart --unlink` prints
   `UNLINKED ... (target intact, 812 entries)`.
3. Finds the holder:

   ```text
   > Get-CimInstance Win32_Process | Where-Object CommandLine -like "*shop-fix-cart*" | Select-Object ProcessId, Name, CommandLine
   18244 node.exe "node" "<parent>\shop-fix-cart\node_modules\.bin\..\next\dist\bin\next" dev
   ```

   The `npm run dev` the user started yesterday. With the user's yes: `taskkill /PID 18244 /T`.
4. `Remove-Item -LiteralPath <parent>\shop-fix-cart -Recurse -Force` succeeds. The branch `fix-cart` was merged
   through pull request #57 at the same head commit, so `git branch -D fix-cart` with the user's yes.

## Output

```text
shop-fix-cart: removed. Git's record was already gone after the first failed remove; only the folder was left.
Held by node.exe 18244 (next dev, started from that folder); stopped with its child processes, with your yes.
Unlinked node_modules -> shop\node_modules first; target intact (812 entries before and after).
Branch fix-cart deleted (PR #57 merged at the same commit). Nothing left behind.
Next time: stop the dev server before removing its worktree.
```
