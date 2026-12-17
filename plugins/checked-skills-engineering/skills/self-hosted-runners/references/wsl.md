# Runners in WSL2 on a Windows PC

## Why a dedicated distribution, locked down

By default WSL mounts every Windows drive under `/mnt/` and lets Linux processes start Windows programs. A job in
a default distribution, under any Linux user, can therefore read and write the Windows user's files and run
`wsl.exe -u root` to become root in the distribution. Without the settings below, a job has the Windows user's
rights. So runners get their own distribution, with interop and automount off.

```powershell
wsl --install -d Ubuntu-24.04 --no-launch           # skip if this distribution is already installed
wsl --export Ubuntu-24.04 "$env:TEMP\ci-base.tar"
wsl --import ci-runners "$env:LOCALAPPDATA\wsl\ci-runners" "$env:TEMP\ci-base.tar" --version 2
Remove-Item "$env:TEMP\ci-base.tar"
```

Then, inside it (`wsl -d ci-runners -u root`), write `/etc/wsl.conf`:

```ini
[boot]
systemd=true

[interop]
enabled=false
appendWindowsPath=false

[automount]
enabled=false
```

Restart it with `wsl --terminate ci-runners`, then check that the Windows side is out of reach. Both of these must
fail: `wsl -d ci-runners -e ls /mnt/c` and `wsl -d ci-runners -e cmd.exe /c ver`.

What is still reachable: the network. A job can connect to services the PC or the local network exposes. Do not run
unauthenticated services on the PC or its network that a job could reach.

Docker: install Docker Engine inside `ci-runners` if jobs need it. Do not turn on Docker Desktop's WSL integration
for this distribution: it would hand jobs the Windows-side Docker daemon and everything in it.

## Running the skill's commands from PowerShell

- Root lines: `wsl -d ci-runners -u root --cd ~ -e sh -c '<commands>'`
- Runner lines: `wsl -d ci-runners -u ci-runner --cd ~ -e sh -c '<commands>'`

Single quotes in PowerShell pass `$`, `\(` and double quotes through unchanged. The registration in step 3 becomes:

```powershell
gh api -X POST repos/<owner>/<repo>/actions/runners/registration-token --jq .token |
  wsl -d ci-runners -u ci-runner --cd ~ -e sh -c 'read -r TOK; TOK=$(printf %s "$TOK" | tr -d "\r")
    N=<runner count>; H=$(hostname | tr A-Z a-z)
    for i in $(seq 1 $N); do [ -f ~/actions-runner-$i/.runner ] && continue
      (cd ~/actions-runner-$i && ./config.sh --unattended --url https://github.com/<owner>/<repo> \
        --token "$TOK" --name "$H-$i" --labels linux-ci --work _work 2>&1 | grep -vi token | tail -2)
    done'
```

`tr -d "\r"` removes the carriage return PowerShell adds when piping. The WSL host name is the Windows computer
name, often in capitals; `tr A-Z a-z` keeps runner names lower case.

## Keeping the distribution running

WSL stops a distribution, and its services with it, a while after the last Windows-side `wsl.exe` process for it
exits. The runners then show `offline`. A scheduled task at logon keeps one process alive (ask before creating it):

```powershell
$action  = New-ScheduledTaskAction -Execute "wsl.exe" -Argument "-d ci-runners -u root -e sleep infinity"
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$limits  = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries
Register-ScheduledTask -TaskName "WSL keep-alive ci-runners" -Action $action -Trigger $trigger -Settings $limits
```

Limits to tell the user:

- Started at logon, the task shows a console window. To hide it and to start the runners before anyone logs on,
  the user can set "Run whether user is logged on or not" on the task in Task Scheduler (it asks for their Windows
  password; they do this themselves).
- While the PC sleeps or hibernates, the runners are offline and jobs queue. A queued job fails after 24 hours.
- Check the task with `Get-ScheduledTask -TaskName "WSL keep-alive*"`.

## Memory

WSL2 runs in one virtual machine with a memory limit (by default a share of the PC's memory). Several test jobs and
containers can exhaust it; then the whole virtual machine stops and every runner goes offline at once. Set
`memory=` and `swap=` under `[wsl2]` in `%UserProfile%\.wslconfig` deliberately (for example half the PC's memory
for the runners), then `wsl --shutdown` to apply. Raise the runner count only with the memory to match.

## The PATH trap

If `appendWindowsPath` is left on, `config.sh` saves the Windows `PATH` into each runner's `.path` file and jobs
find Windows programs first. With the settings above it cannot happen. Otherwise, overwrite each runner's `.path`
with `/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin` and restart that runner while it is not busy.
