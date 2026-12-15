---
name: self-hosted-runners
description: "Use when someone wants a private GitHub repository's Actions jobs to run on their own Linux machine, server or WSL2, asks whether that is safe for a repository, ran out of Actions minutes, has a runner that went offline or a job failing on one over sudo or apt, or wants to remove runners and go back to GitHub-hosted ones, even as a quick question. Load this skill first, before reading workflow files, running commands or answering. It moves a private repository's Actions jobs onto self-hosted runners installed as systemd services, so hosted minutes stop being billed. Do not load it to register a runner for a public or open-source repository: that is refused, since forks could run code on the machine. Not for Kubernetes or autoscaled runners, or Windows and macOS runners."
license: MIT
---

# Self-hosted GitHub Actions runners on your own Linux or WSL machine

GitHub bills no minutes for jobs on self-hosted runners (artifact and cache storage still count). A team that has
run out of Actions minutes can run the same workflows on a machine it already owns: a Linux box, or a Windows PC
through WSL2. This skill registers runners for one repository, installs them as systemd services, replaces what
GitHub's hosted image provided, proves the move with one pull-request run, and says how to operate, recover and
retire them.

| Stays the same | Changes |
|---|---|
| Workflows, job names, required checks, branch protection, triggers, concurrency, artifacts | `runs-on: ubuntu-*` becomes `runs-on: [self-hosted, linux, x64]` |
| Windows and macOS jobs (they stay on GitHub, still billed) | Steps that used `sudo` or `apt`: the packages move to the host |
| | Capacity: N runners run N jobs at once; the rest queue |

## Security first: when not to do this

A job runs on the host with the runner user's rights, and anyone who can get a workflow to run can run code there.
Explain this and stop when any of these is true:

- **The repository is public.** Anyone can open a pull request. GitHub's hardening guide says self-hosted runners
  should almost never be used for public repositories.
- **Forks can run workflows.** Check `gh api repos/<owner>/<repo> --jq '.visibility, .allow_forking'`, and in
  Settings, Actions, General, that workflows from fork pull requests do not run. For a private repository, anyone
  with read access who can fork it could otherwise open a pull request that runs on the host.
- **A workflow uses `pull_request_target`.** The scan in step 1 flags it as `security`.

In a private repository the people who can push are trusted with a shell on this machine, and so is every
dependency's install script. [references/security.md](references/security.md) is the threat model and the
hardening list. **On WSL, read [references/wsl.md](references/wsl.md) first:** by default a job inside WSL can read
and write the Windows user's files and run Windows programs, so a dedicated distribution with interop and
automount turned off is required, not optional.

## What it needs

- **repository** (required): `owner/name` of a private repository the user administers. Ask; never guess.
- **host** (required): a Linux machine with systemd, or a WSL2 distribution with systemd on. Ask which.
- **runner count** (optional, default 2): jobs at once. Suggest one runner per 4-8 cores and 4-8 GB of free memory
  for a typical Node or Python test job; the user chooses.
- **runner user** (optional, default a new account named `ci-runner`): the account the services run as. It must
  hold no credentials: not the user's own account, which has their `gh` token, SSH keys and cloud logins. If the
  user insists on their own account, list what is in its home folder (`~/.ssh`, `~/.config/gh`, `~/.aws`,
  `~/.docker/config.json`, `~/.npmrc`) and warn before going on.

Every step that creates a user, installs a service, mints a registration token or edits a workflow waits for the
user's explicit yes in the conversation.

## Steps

Commands are for a shell on the Linux host: `root$` lines as root, `runner$` lines as the runner user
(`sudo -iu ci-runner` on Linux). On WSL, [references/wsl.md](references/wsl.md) shows how to run the same lines
from PowerShell. `gh` runs wherever the user is signed in.

### 1. Preflight (reads only)

```bash
gh auth status                                                         # signed in, with admin on the repo
gh api repos/<owner>/<repo>/actions/runners --jq '.total_count'        # runners already registered
gh api repos/actions/runner/releases/latest --jq '.tag_name'           # current runner version
nproc; free -g | head -2; df -h / | tail -1; systemctl is-system-running
python3 scripts/scan_workflows.py <path to the repo checkout>
```

- `systemctl is-system-running` must say `running` or `degraded`.
- [scripts/scan_workflows.py](scripts/scan_workflows.py) reads the workflows and composite actions and prints each
  line that assumes the hosted image: `security` (stop), `review` (look by hand), `host`, `share`, `stays-hosted`
  (Windows and macOS labels) and `runs-on` (Ubuntu labels to change, counted). It does not read scripts the steps
  call: grep `package.json` and `scripts/` for `sudo`, `apt` and `--with-deps` too.
- The hosted image also had tools no step installs. Check the ones the `run:` lines use, for example
  `for t in git jq zip unzip zstd curl make gcc python3 docker; do command -v $t >/dev/null || echo "missing $t"; done`.
- Plan 3-5 GB of disk per runner for a typical checkout with dependencies, more if jobs start containers.

### 2. Create the runner user and download (as root, then the runner user)

```bash
root$   useradd -m -s /bin/bash ci-runner          # add -G docker only if jobs need Docker (docker = root)
runner$ V=<tag without the leading v>; N=<runner count>; set -e; cd ~
runner$ [ -f actions-runner-$V.tar.gz ] || curl -fsSLo actions-runner-$V.tar.gz \
          https://github.com/actions/runner/releases/download/v$V/actions-runner-linux-x64-$V.tar.gz
runner$ echo "<sha256 for linux-x64 from the release notes>  actions-runner-$V.tar.gz" | sha256sum -c -
runner$ for i in $(seq 1 $N); do [ -f actions-runner-$i/.runner ] && continue
          mkdir -p actions-runner-$i && tar xzf actions-runner-$V.tar.gz -C actions-runner-$i; done
runner$ chmod -R go-rwx ~/actions-runner-*
```

On an ARM host use the `linux-arm64` tarball. A folder that already holds `.runner` is configured: skip it, or
retire that runner first ([references/operating.md](references/operating.md)).

### 3. Register (as the runner user; the token never shows)

One registration token covers every runner and is valid for one hour. It travels on standard input, never in a
command line you type or a file:

```bash
gh api -X POST repos/<owner>/<repo>/actions/runners/registration-token --jq .token |
  sudo -iu ci-runner sh -c 'read -r TOK; N=<runner count>; H=$(hostname | tr A-Z a-z)
    for i in $(seq 1 $N); do [ -f ~/actions-runner-$i/.runner ] && continue
      (cd ~/actions-runner-$i && ./config.sh --unattended --url https://github.com/<owner>/<repo> \
        --token "$TOK" --name "$H-$i" --labels linux-ci --work _work 2>&1 | grep -vi token | tail -2)
    done'
```

`config.sh` shows the token in the process list for a moment; on a shared machine, register when no one else is
logged in. The default labels `self-hosted,Linux,X64` are added as well.

### 4. Install as services (as root)

```bash
root$ for i in $(seq 1 <runner count>); do (cd ~ci-runner/actions-runner-$i && ./svc.sh install ci-runner && ./svc.sh start); done
gh api repos/<owner>/<repo>/actions/runners --jq '.runners[]|"\(.name) \(.status) busy=\(.busy)"'
```

Every runner must show `online`. `svc.sh` writes `actions.runner.<owner>-<repo>.<name>.service`, enabled at boot
and restarted on failure. The runner updates itself when GitHub releases a new version.

### 5. Replace what the hosted image provided

As root, install every package the scan flagged as `host` and every tool the preflight found missing, then remove
those steps. Playwright's browser libraries are the common case:

```bash
root$ cd /tmp && DEBIAN_FRONTEND=noninteractive npx -y playwright@<the repo's @playwright/test version> install-deps chromium
```

Then change `playwright install --with-deps chromium` to `playwright install chromium`. `npx` needs Node and npm on
the host (the runner's bundled Node has no npm).

### 6. Fix what runners sharing one host break

Runners on one machine share its home folder, ports, CPU and Docker. Apply every `share` finding using
[references/sharing-traps.md](references/sharing-traps.md): `dest:` on `pnpm/action-setup`, no `cache:` on
`setup-*`, a port per runner, test worker caps, teardown of anything a job starts, root-owned files from containers.

### 7. Change `runs-on`, and prove it with the pull request's own run

On a branch, change each `runs-on` finding to `runs-on: [self-hosted, linux, x64]` (or `[self-hosted, linux-ci]`
to pin these runners), leave `stays-hosted` lines alone, and re-run the scan: the Ubuntu count must be 0. Open the
pull request. A pull-request run uses the workflow from its branch, so it lands on the new runners:

```bash
gh run list -R <owner>/<repo> -c <head commit sha> --json databaseId,workflowName,status
gh api repos/<owner>/<repo>/actions/runs/<run id>/jobs --jq '.jobs[]|"\(.name) \(.status) \(.conclusion) runner=\(.runner_name)"'
```

Every job must be `completed success` on one of the new runners. A first failure is almost always a host
assumption from step 1: fix the host and re-run; never add `sudo` to the workflow. Name the workflows a pull
request cannot prove (push to main, schedule, release, deploys): run them with `workflow_dispatch`, or leave them
hosted. Merging stays the user's call.

### 8. Operate, recover, retire

[references/operating.md](references/operating.md): capacity, disk, a second repository, a runner that goes
offline, going back to hosted runners in an emergency, and full teardown.

## What it never does

- Registers a runner for a public repository or one whose forks can run workflows.
- Prints, logs or stores a registration or removal token.
- Adds sudo or apt steps to a workflow to make it pass.
- Installs a service, creates a user or a scheduled task, or merges the workflow change without the user's explicit yes.
- Deletes Docker volumes or runner folders while a runner reports busy.

## Output

A short report: repository and host, runners registered (name, status), the runner user, host packages installed,
workflow changes (Ubuntu labels before and after, what stays hosted), the proof run with each job's runner, the
workflows not yet proven, and the teardown commands. A worked example:
[examples/two-runners-on-wsl.md](examples/two-runners-on-wsl.md).
