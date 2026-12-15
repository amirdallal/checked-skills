# Security for self-hosted runners

GitHub's "Security hardening for GitHub Actions" has a section on self-hosted runners; the OWASP GitHub Actions
cheat sheet covers the same ground. Their central advice: self-hosted runners should almost never be used for
public repositories, because anyone who can open a pull request may be able to run code on the machine. This file
is the threat model for the case this skill allows (a private repository, persistent runners on a machine you
own) and the list to apply.

## Who can run code on the host

- **Everyone with push access.** A branch push runs the workflow from that branch, so anyone who can push can
  change a workflow and run any command. Treat push access as a shell on this machine.
- **Every dependency.** Install scripts (`postinstall`, `setup.py`, build plugins) run during the job. A compromised
  package runs on the host, not in GitHub's throwaway machine.
- **Automated pull requests.** Dependabot or Renovate branches run the workflow with the new dependency in place.
- **Anyone who can inject text into a `run:` step.** `${{ github.event.pull_request.title }}`, branch names, issue
  bodies and commit messages used inside `run:` become shell code. Pass them through `env:` and quote them.
- **Fork pull requests**, if forks are allowed to run workflows. This skill refuses that case.

## Do not proceed when

- The repository is public, or will be made public while the runners are attached.
- Forks can run workflows (private forks plus the "Run workflows from fork pull requests" setting).
- A workflow uses `pull_request_target`, or a `workflow_run` workflow checks out a pull request's code.

## Reduce what a job can reach

- **A dedicated runner user** with nothing in its home folder: no `gh` login, SSH keys, cloud credentials, browser
  profiles or package registry tokens. Not in the `sudo` group. In the `docker` group only if jobs need Docker,
  knowing that `docker` group membership equals root on the host.
- **On WSL, a dedicated distribution with interop and automount off** ([wsl.md](wsl.md)). Without it a job can
  read the Windows user's files and run Windows programs.
- **The network.** A job can reach the local network: a NAS, the router's admin page, other machines, cloud
  metadata addresses on a cloud host. Put the runner host where nothing it can reach trusts it.
- **Minimum workflow secrets.** Tests that do not need a production key do not get one. Prefer short-lived
  credentials (OpenID Connect) over long-lived keys. Keep deploy jobs on hosted runners if in doubt.
- **`permissions:` at the top of each workflow**, for example `contents: read`, so the job's `GITHUB_TOKEN` cannot
  write unless a job asks for it.
- **Pin third-party actions to a full commit SHA.** A moved tag runs new code on your machine.
- **Clear state between jobs.** A persistent runner keeps what the last job left: `docker login` credentials,
  `~/.npmrc`, git config, caches. Do not log in to registries in a way that persists, or log out in an
  `if: always()` step or a job-completed hook ([sharing-traps.md](sharing-traps.md)).

## Persistent, ephemeral or just-in-time

This skill installs **persistent** runners: one process takes job after job, and files a job leaves behind are
there for the next one. That suits one trusted team on a private repository, and reused checkouts are fast.

**Ephemeral** runners (`config.sh --ephemeral`) take one job and unregister. **Just-in-time** runners are
created through the REST API for a single job, with no registration token at all. Both need automation that
creates a fresh runner, ideally in a fresh container or virtual machine, for each job. Choose them when less
trusted code must run, or when leftovers between jobs are not acceptable. Building that (Actions Runner Controller
on Kubernetes, or a container-per-job script) is outside this skill.

In an organization, put the runners in a **runner group** limited to the repositories that need them, so no other
repository's workflows can target them.

## Tokens

- The registration token is valid for one hour. Never print it, write it to a file, or paste it into a chat or log.
  `config.sh` receives it on its command line, visible in the process list for a moment.
- Each runner's own credentials are in `.credentials`, `.credentials_rsaparams` and `.runner` in its folder. Keep the
  folders readable by the runner user only (`chmod -R go-rwx ~/actions-runner-*`).
- To cut off a runner that may be compromised: remove it in Settings, Actions, Runners, or
  `gh api -X DELETE repos/<owner>/<repo>/actions/runners/<id>`, then rebuild the host.
