# Example: two runners on a Windows PC through WSL2

## Input

> We keep running out of Actions minutes on `acme/shop` (private, forking off). I have a Windows PC with WSL,
> 16 cores, 32 GB. Can CI run there instead?

The repository's `.github/workflows/ci.yml` has a `test` job (pnpm, `actions/setup-node` with `cache: pnpm`) and an
`e2e` job that runs `sudo apt-get install -y jq`, `playwright install --with-deps chromium` and starts the app on
`localhost:3000`.

## What the skill does

1. Confirms the repository is private, forking is off, and no workflow uses `pull_request_target`. Explains that
   anyone who can push will be able to run code on the PC, and that a dedicated WSL distribution is needed. The
   user agrees to 2 runners and a distribution named `ci-runners`.
2. Runs the preflight. The scan prints:

   ```text
   .github/workflows/ci.yml:10: runs-on: Ubuntu label ubuntu-latest: change to self-hosted
   .github/workflows/ci.yml:13: share: pnpm/action-setup without dest: runners sharing one home folder delete each other's pnpm; set dest: ${{ runner.temp }}/setup-pnpm
   .github/workflows/ci.yml:19: share: setup-* cache saves to GitHub's cache in a post step and can fail it on a persistent host: remove it
   .github/workflows/ci.yml:23: runs-on: Ubuntu label ubuntu-latest: change to self-hosted
   .github/workflows/ci.yml:26: host: sudo cannot answer a password prompt in a runner service: install the package on the host, drop the step
   .github/workflows/ci.yml:26: host: a system package on every run: install it on the host once, then remove this step
   .github/workflows/ci.yml:27: host: --with-deps calls apt through sudo: run 'playwright install-deps' on the host once, then drop --with-deps
   .github/workflows/ci.yml:28: share: a fixed port: two jobs on one host will collide; derive the port from the runner name
   scan_workflows: 1 file(s), 2 Ubuntu label(s) to change, 0 staying hosted, 6 other finding(s)
   ```

   No `security` finding, so the move can go ahead.
3. With the user's yes at each step: creates `ci-runners` with interop and automount off and checks `/mnt/c` is
   unreachable; creates `ci-runner`; downloads and checks the runner tarball; registers `desktop-1` and
   `desktop-2` with the token piped in; installs both services; both show `online`. Creates the keep-alive task
   and tells the user the runners are offline while the PC sleeps.
4. Installs `jq` and Playwright's Chromium libraries in the distribution as root.
5. Edits the workflow on a branch: two `runs-on: [self-hosted, linux, x64]` (the scan then counts 0 Ubuntu
   labels), `dest:` on the pnpm step, no `cache:`, no `sudo apt-get` step, `playwright install chromium`, and port
   `3100 + runner number`.

## Output

```text
Runners for acme/shop in WSL distribution ci-runners (interop and automount off), user ci-runner:
  desktop-1 online, desktop-2 online. Services enabled; keep-alive task at logon. Offline while the PC sleeps.
Host packages: jq, Playwright Chromium dependencies (playwright 1.49.1).
Workflow: Ubuntu labels 2 -> 0; nothing stays hosted; pnpm dest; setup-node cache removed; apt step removed;
  --with-deps removed; e2e port from runner number.
Proof: pull request #42 at its head commit: ci / test success on desktop-1, ci / e2e success on desktop-2.
Not proven by the pull request: release.yml (runs on tags). Run it with workflow_dispatch, or leave it hosted.
Merge is yours. Teardown: references/operating.md, "Retire".
```
