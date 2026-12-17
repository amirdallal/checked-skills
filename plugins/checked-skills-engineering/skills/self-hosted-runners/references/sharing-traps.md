# Several runners on one host: what breaks, and the fix

A hosted runner is a fresh virtual machine per job, thrown away afterwards. Self-hosted runners on one machine are
the opposite: they persist between jobs and share one home folder, one network, one CPU and one Docker daemon.
Each row below is a failure seen in practice when two or three runners first ran a Node monorepo's CI on one
machine. Apply the fixes before the proof run, not after the first red one.

| Symptom | Cause | Fix |
|---|---|---|
| `pnpm/action-setup` fails with `ENOENT ... uv_cwd` or "self-installer exits with code 1" | The runners share `$HOME`. The action deletes its default `~/setup-pnpm` on every install, under a neighbouring job | `dest: ${{ runner.temp }}/setup-pnpm` on every `pnpm/action-setup` step |
| Unit tests time out at their default limit only when several jobs run at once | Each test runner starts a worker per core, so three runs on one machine start three times the workers | Cap workers in the workflow's `env:`. For Vitest: `VITEST_MIN_THREADS: 1`, `VITEST_MAX_THREADS: 4`, `VITEST_MIN_FORKS: 1`, `VITEST_MAX_FORKS: 4` (set the minimum too, or a machine with fewer cores than the maximum fails). For Jest: `--maxWorkers=4` |
| Browser test assertions time out on a busy host | Several jobs share the CPU; a 5-second default expectation is too tight | Raise the assertion timeout on CI only (Playwright: `expect: { timeout: 15000 }` when `process.env.CI`) |
| The `Post Run actions/setup-node` step fails a job whose steps all passed ("Path Validation Error") | `cache:` on `setup-*` saves the package store to GitHub's cache in a post step. On a persistent host it gains nothing and fails when the store path cannot be resolved | Remove `cache:` from `actions/setup-node` and the other `setup-*` actions |
| Two jobs install Playwright browsers at once and one fails or finds a half-written browser | Both download into the runner user's shared `~/.cache/ms-playwright` | Set `PLAYWRIGHT_BROWSERS_PATH: ${{ runner.temp }}/ms-playwright` per job, or install the browsers once on the host and skip the per-job install |
| A database or app container is still running after the job; the next job starts another | Nothing stops what the job started: the hosted machine used to be discarded | A last step with `if: always()` that stops what the job started (`docker compose down -v`, your stack's stop command) |
| The `if: always()` teardown did not run | The job was cancelled hard, timed out, or the runner restarted | A job-completed hook: set `ACTIONS_RUNNER_HOOK_JOB_COMPLETED=<path to a cleanup script>` (and `ACTIONS_RUNNER_HOOK_JOB_STARTED` for a pre-clean) in each runner's `.env` file, then restart the runner. The script removes containers by the CI name prefix |
| The next job on the same runner fails with "address already in use" on its own ports | A start that failed half-way left containers behind that the stop command does not see | Before starting, and in the teardown, remove containers by a name filter only CI uses: `docker ps -aq --filter name=<ci prefix> \| xargs -r docker rm -f`, then its network and volumes. Never do this while the runner reports `busy=true` |
| Checkout fails with `EACCES` or "Permission denied" on files in `_work` | A job container or service container ran as root and left root-owned files in the workspace | Run containers with `--user $(id -u):$(id -g)`, or add a job-started hook that runs `docker run --rm -v "$GITHUB_WORKSPACE:/w" alpine chown -R $(id -u):$(id -g) /w` |
| Every end-to-end test in one job fails while a parallel job's pass | Both jobs start the app on the same fixed port (often 3000), so one job tests the other's build | A port per runner, for example `3100 + <the number at the end of $RUNNER_NAME>`, exported to `$GITHUB_ENV` and used for the app and the test base URL |
| A service container fails with "port is already allocated" | `services:` with `ports: - 5432:5432` binds the same host port for every job | Drop the fixed host port (`- 5432`) and read the mapped one from `${{ job.services.<name>.ports['5432'] }}` |
| A random free port collides with a container's port block | `listen(0)` picks from the ephemeral range, which may overlap ports a stack reserves | Use the deterministic port per runner above, outside every block a stack uses |
| Browser tests fail with `net::ERR_NETWORK_CHANGED` mid-run | Starting or stopping containers on the host changes virtual network interfaces under a running browser. A container in a restart loop does it every few seconds | Run the container-heavy job on one labelled runner only (`runs-on: [self-hosted, stack]`, label added with `gh api -X POST repos/<owner>/<repo>/actions/runners/<id>/labels -f 'labels[]=stack'`). Check `docker ps -a --filter status=restarting` is empty |
| `EACCES` noise on `/mnt/c/...` paths, or a Windows `node.exe` found first (WSL) | The Windows `PATH` leaked into each runner's `.path` file | Turn off `appendWindowsPath` ([wsl.md](wsl.md)), or overwrite `.path` and restart the runner |
| Disk fills over a few weeks | Checkouts are reused, but container volumes and tool caches pile up | See the disk entry in [operating.md](operating.md) |

## Checking a fix

Push the workflow change and watch two jobs run at the same time. A trap that depends on timing, such as ports or
workers, shows only when jobs overlap: push twice in quick succession, or re-run a job while another is running.
