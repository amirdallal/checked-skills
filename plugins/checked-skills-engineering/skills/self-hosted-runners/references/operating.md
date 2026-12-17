# Operating, recovering and retiring the runners

## Capacity

N online runners run N jobs at once. Further jobs queue: free, only slower. A job that no runner picks up within
24 hours fails. Add a runner only when the machine has the cores and memory for one more job alongside whatever
else it runs. Watch `uptime` and `free -g` during a busy hour first. If the machine is often off, a required check
cannot pass while it is off, so merges wait for it.

## Disk

Each runner reuses its checkout in `_work/<repo>/<repo>`. Container images, volumes and tool caches pile up. When
`df -h` climbs, and only when every runner shows `busy=false`:

```bash
gh api repos/<owner>/<repo>/actions/runners --jq '.runners[]|"\(.name) busy=\(.busy)"'
docker system prune -f            # stopped containers, unused networks, dangling images
docker volume ls                  # then remove named volumes CI created, by name
```

Ask before any prune: it deletes data. On recent Docker versions `docker volume prune` removes only anonymous
volumes; named Compose volumes need `docker volume rm`. If the host's Docker daemon is shared with a developer's
own containers (Docker Desktop on Windows), a prune hits those too: that is one more reason for a dedicated
distribution with its own Docker Engine.

## A second repository on the same host

A runner registered to a repository serves only that repository, and a personal account has no organization-level
runners. For a second repository, register a separate set of folders (`actions-runner-<repo2>-1`, ...) with its own
registration token and a label naming that repository. Host packages serve both. Within an organization, register
runners once at the organization level, in a runner group limited to the chosen repositories.

## A runner shows offline

1. As root: `systemctl list-units 'actions.runner.*' --all`. For each inactive one,
   `cd ~ci-runner/actions-runner-<n> && ./svc.sh status`, then `./svc.sh start`.
2. On WSL, from Windows: `wsl -l -v`. A `Stopped` distribution took the services with it. Start it
   (`wsl -d <distro> -e true`) and check the keep-alive task: `Get-ScheduledTask -TaskName "WSL keep-alive*"`.
   After a reboot, runners stay offline until someone logs on, unless the task runs whether or not anyone is
   logged on ([wsl.md](wsl.md)). While the PC sleeps they are offline.
3. Read the logs: `journalctl -u 'actions.runner.*' -n 50`, and `_diag/` in the runner folder.
4. A runner that does not connect for 14 days is removed by GitHub. Register it again (steps 2-4 of the skill;
   delete its `.runner` file first).

## Back to hosted runners in an emergency

One pull request: change `runs-on` back to `ubuntu-latest`, and restore `--with-deps` and any `apt` step that moved
to the host. Minutes bill again from the moment it merges. The runners can stay registered and idle.

To switch without a pull request next time, make the label a repository variable from the start:
`runs-on: ${{ vars.RUNNER_LABELS && fromJSON(vars.RUNNER_LABELS) || 'ubuntu-latest' }}` with `RUNNER_LABELS` set to
`["self-hosted","linux","x64"]`. Deleting the variable sends jobs back to hosted runners. Steps that need the host's
packages must then work on both.

## Retire (teardown)

First change every workflow's `runs-on` away from `self-hosted`, or its jobs will queue and fail after 24 hours.
Then for each runner, as root and then as the runner user:

```bash
root$ cd ~ci-runner/actions-runner-<n> && ./svc.sh stop && ./svc.sh uninstall
gh api -X POST repos/<owner>/<repo>/actions/runners/remove-token --jq .token |
  sudo -iu ci-runner sh -c 'read -r TOK; cd ~/actions-runner-<n> && ./config.sh remove --token "$TOK" 2>&1 | grep -vi token'
```

Check `gh api repos/<owner>/<repo>/actions/runners --jq .total_count` dropped. Then delete the runner folders and,
once no runner is left, the runner user (`userdel -r ci-runner`). On WSL, remove the keep-alive task
(`Unregister-ScheduledTask -TaskName "WSL keep-alive ci-runners"`) and, if it served nothing else, the distribution
(`wsl --unregister ci-runners`, which deletes everything in it: ask first).
