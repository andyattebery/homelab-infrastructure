# restic_client_macos

The Mac's side of the restic backup: Homebrew's restic and resticprofile, a copy of resticprofile signed with a
certificate of the owner's, which holds the backup's Full Disk Access, and the launchd jobs that run it. topgrade signs
each new version. Design: `research/mac-backup/design.md`.

## Status: Production

While `restic_client_macos_scheduled` is true, it backs up the Mac's home folder every hour, and `~/Library/Containers` by
itself once a day.

## The certificate

A self-signed code-signing certificate in the login keychain, named as `restic_client_macos_signing_identity`
says. Where none has that name, the role makes one with `files/create-signing-certificate.sh`: openssl makes
the key and certificate, and `security import` puts them in the keychain. The key exists as a file only until
then, and is never printed. The script then signs a copy of a system program to prove the certificate works.
At that first signing macOS may ask whether codesign can use the key: type your login password and choose
Always Allow, or every signing asks again. A new certificate means granting the access again.

## Inputs

Required:
- `restic_client_macos_repository`. The repository's address with its login, such as
  `rest:http://<user>:<password>@<host>:8000/<user>/`. The repository has to exist: the role never makes one. If it's
  wrong, every run fails.
- `restic_client_macos_password`. The password that encrypts the backups. Without it nobody can read them.

Optional:
- `restic_client_macos_resticprofile_path`, default
  `{{ ansible_facts['user_dir'] }}/.local/libexec/restic-backup/resticprofile`. The signed copy, which the
  backup's launchd job starts. Its access is tied to this path: a different one means granting it again.
- `restic_client_macos_homebrew_resticprofile_path`, default `/opt/homebrew/bin/resticprofile`. What the copy is
  made from. If it's wrong, every signing fails, loudly, and the copy stays as it was.
- `restic_client_macos_sign_script_path`, default
  `{{ ansible_facts['user_dir'] }}/.local/libexec/restic-backup/sign-resticprofile`. The script topgrade runs.
- `restic_client_macos_identifier`, default `local.backup.resticprofile`. Changing it means granting the access
  again.
- `restic_client_macos_signing_identity`, default `Mac backup signing`. If no certificate has this name, the
  role makes one. A different certificate means granting the access again.
- `restic_client_macos_signing_certificate_days`, default `3650`. Used only when the role makes the
  certificate. Once it has expired, codesign can't sign a new version with it [I].
- `restic_client_macos_topgrade_dropin_dir`, default `{{ ansible_facts['user_dir'] }}/.config/topgrade.d`, where
  topgrade 18.0.0 looks when `XDG_CONFIG_HOME` is unset. If it's wrong, topgrade never signs a new version and
  the copy stays on the old one.
- `restic_client_macos_restic_path`, default `/opt/homebrew/bin/restic`. If it's wrong, every run fails: a launchd job
  has no Homebrew in its PATH to find another.
- `restic_client_macos_config_dir`, default `{{ ansible_facts['user_dir'] }}/.config/resticprofile`. Outside the folders
  resticprofile searches, its commands need `--config`.
- `restic_client_macos_profile`, default `home`. The profile's name, also in the job's. A new name makes a second job, so
  take the old one away first (below).
- `restic_client_macos_host`, default `{{ inventory_hostname }}`. The name the backups are stored under. After a change
  restic sees no earlier backup: the next run reads every file again, and a cleanup counts the old backups apart.
- `restic_client_macos_excludes`, default `[]`, so everything is backed up. Paths in the home folder that are left out,
  each with everything below it. They are restic patterns: `*`, `?` and `[` are wildcards, and `$` is written `$$`.
- `restic_client_macos_separate`, default `[]`. Folders with a backup of their own, on a schedule of their own (below). The
  main backup leaves them out, so a folder whose own job never runs has no backup. Each entry has:
  - `name`, in small letters, digits and hyphens. The profile's name, also in the job's. A new name makes another job, so
    take the old one away first (below).
  - `path`, in the home folder.
  - `schedule`, in resticprofile's form. `"12:30"` is every day at that time.
  - `healthchecks_ping_url`, if it has a check. Without one, nobody hears that a run failed.
- `restic_client_macos_schedule`, default `""`. When the backup runs, in resticprofile's form, such as `hourly`. Empty,
  the role makes no job, and leaves one that's there alone.
- `restic_client_macos_scheduled`, default `true`. False takes away the launchd job of every backup that has a schedule in
  the inputs, and keeps everything else
  (below, "Taking the jobs away"). False on a Mac where nothing else is scheduled for these folders means no backups, and
  nothing says so but an alert on the repository's side.
- `restic_client_macos_launch_agents_dir`, default `{{ ansible_facts['user_dir'] }}/Library/LaunchAgents`, and
  `restic_client_macos_path`, default `/usr/bin:/bin:/usr/sbin:/sbin`: where resticprofile puts its job files, and where the
  role finds `launchctl` and `pgrep`. Both exist for the role's test. Another value on a real Mac makes the role look for
  jobs where there are none.
- `restic_client_macos_lock_wait`, default `6h`. How long a run waits for a repository that `forget`, `prune` or `check`
  has locked, before it fails.
- `restic_client_macos_log_path`, default `{{ ansible_facts['user_dir'] }}/Library/Logs/restic-backup.log`. Every run is
  added to it, and nothing shortens it. A folder with a backup of its own has its own log beside it, such as
  `restic-backup-containers.log`.
- `restic_client_macos_healthchecks_ping_url`, default `""`. Pinged at the start and the end of every run, with the errors
  when it failed. Empty, nobody hears that a run failed.

## Example

From the Mac's playbook, among the play's variables:

```yaml
restic_client_macos_scheduled: "{{ mac_backup_scheduler == 'resticprofile' }}"
restic_client_macos_repository: "{{ mac_backup_repository }}"
restic_client_macos_healthchecks_ping_url: "https://healthchecks.{{ tailscale_tailnet }}/ping/{{ healthchecks_checks_uuids['macbook-pro-01-backup'] }}"
restic_client_macos_schedule: hourly
restic_client_macos_separate:
  - name: containers
    path: Library/Containers
    schedule: "12:30"
    healthchecks_ping_url: "https://healthchecks.{{ tailscale_tailnet }}/ping/{{ healthchecks_checks_uuids['macbook-pro-01-containers'] }}"
restic_client_macos_excludes: "{{ mac_backup_excludes }}"
```

and among its tasks, the role in three parts, with another program's role between the last two:

```yaml
- name: Configure restic_client_macos, all but its jobs
  ansible.builtin.import_role:
    name: restic_client_macos
    tasks_from: setup

- name: Take resticprofile's jobs away
  when: mac_backup_scheduler == 'resticbar'
  ansible.builtin.import_role:
    name: restic_client_macos
    tasks_from: jobs

- name: Make resticprofile's jobs
  when: mac_backup_scheduler == 'resticprofile'
  ansible.builtin.import_role:
    name: restic_client_macos
    tasks_from: jobs
```

`mac_backup_scheduler` is a variable of that Mac: which program has the backups' start times. A playbook with this role alone
names it whole, as `name: restic_client_macos`, and gets both parts in order.

## The jobs

resticprofile makes them: `local.resticprofile.home.backup`, and one for each folder with a backup of its own, such as
`local.resticprofile.containers.backup`. They are launchd agents in `~/Library/LaunchAgents`, loaded into the login's own
domain, `gui/<uid>`. launchd starts a run that was missed during sleep at the next wake. Two can run at once. A job starts
the program that scheduled it, so the role has the signed copy do that.

Scheduling always makes a new job, which stops a run in progress. The role does it only when `profiles.yaml` changed, for
every job, or when launchd doesn't know one. A stopped run is no loss: the next one uses what was already stored.

Start a run now with `launchctl kickstart "gui/$(id -u)/local.resticprofile.home.backup"`. During a run,
`kill -INFO $(pgrep -x restic)` adds a line with the progress to the log.

Stop a job for a while, on a phone's hotspot say, and load it again:

```bash
launchctl bootout "gui/$(id -u)/local.resticprofile.home.backup"
launchctl bootstrap "gui/$(id -u)" ~/Library/LaunchAgents/local.resticprofile.home.backup.agent.plist
```

Take a job away with `resticprofile --name home unschedule`, before its name goes from the settings. If the job wasn't
loaded, that command leaves its file in `~/Library/LaunchAgents`: delete it too.

## Taking the jobs away

With `restic_client_macos_scheduled: false` the role takes its launchd jobs away and keeps the rest. In order:

1. It looks for a backup in progress, by the signed copy's own path, and stops if there is one: taking a job away stops its
   run. Nothing is changed then. Run again once the backup has ended.
2. It unloads each job that launchd knows (`launchctl bootout`), and waits until launchd has let go of it.
3. It deletes each job file. A job file that stays is loaded again at the next login.

What stays: resticprofile, its settings, the signed copy with its Full Disk Access, and topgrade's hook. So resticprofile's
commands still work in a terminal: listing, finding, restoring. A backup started that way still pings its Healthchecks check,
which starts that check again if it was paused.

With `true` again, the role has the signed copy make both jobs anew (`schedule`), as on a first run.

The role makes a job anew when the settings changed in this run, when launchd doesn't know the job, when its file is gone,
or when its file is older than `profiles.yaml`. The last is for a run that changed the settings and stopped before it got to
the jobs: the next run finds the settings unchanged, and the file's date still says that the job is the old one.

Not with `resticprofile unschedule`: resticprofile 0.35.0 runs `launchctl bootout` first and returns at its error before it
deletes the job file (`schedule/handler_darwin.go`, `RemoveJob`). For a job that isn't loaded, because it was switched off in
System Settings say, the file would stay and come back at the next login.

**The role in parts.** `tasks/main.yaml` is two files: `setup.yaml`, everything but the jobs, and `jobs.yaml`, which makes the
jobs or takes them away. A playbook can run them apart (`tasks_from: setup`, `tasks_from: jobs`), `setup` first. That is for
handing the schedule over to another program, or back: whichever gives the start times up comes first, so the two are never
both scheduled. The cost: between the two parts nothing is scheduled, for as long as the other program's role takes. If that
role stops there, nothing is scheduled until a run gets through.

## A folder with a backup of its own

restic keeps the extended attributes of files and folders in the listing of the folder they're in, and stores a changed
listing again as a whole. macOS puts every sandboxed app's icon into an attribute of its folder in `~/Library/Containers`.
On one Mac that was 443 MB for 336 apps, so every backup with a change in there stored 0.53 GB more, on the server and in
restic's cache on the Mac (`research/mac-backup/churn.md`). restic 0.20.0 can't leave attributes out
([#3643](https://github.com/restic/restic/issues/3643)). By itself and once a day, that folder costs this once a day.

Look for such a folder when small changes make big backups: `restic cat tree latest:<folder> | wc -c` prints the size of a
folder's listing.

The two are separate backups in one repository, so `forget` keeps its number of each, and a whole home folder comes back by
restoring both.

## The settings

`~/.config/resticprofile` is one of the folders resticprofile searches, so `resticprofile home.snapshots` and
`resticprofile home.find <name>` work in any terminal. With a `*` in the name, run it from `/`: resticprofile lets the shell
fill it in from the folder you're in. All the steps for getting files back are in `research/mac-backup/design.md`.

In `~/.config/resticprofile`, readable only by you:
- `profiles.yaml`, the settings;
- `excludes`, what's left out of every backup;
- `excludes-separate`, the folders with a backup of their own, which the main one leaves out;
- `repository`, the address with the login, and `password`.

The login is in a file because resticprofile copies every `RESTIC_` variable of a profile into the launchd job, where
`launchctl print` shows it.

## When a run fails

A file that can't be read makes the run fail, though everything else is stored. So does every run after it, until the file can
be read, is gone or is left out. The error is in the log, and Healthchecks gets it with the ping. With Full Disk Access, macOS's
privacy checks blocked nothing (dry run of the whole home folder, macOS 27.2).

| The error | What it is | What to do |
|---|---|---|
| `open <a file>: operation not permitted` | macOS keeps some files closed, whatever a program's access: some to everybody while the screen is locked, some to all but the program that made them. It makes new ones at any time (`research/mac-backup/mac-file-access.md`) | one of macOS's own: add the file, or the smallest folder that holds them, to `restic_client_macos_excludes`. One of an app's or your own isn't in the backup: export it from its app |
| `openfile for readdirnames failed: open <a folder>: operation not permitted`, for folders such as `~/Library/Safari` | the signed copy has lost its Full Disk Access | grant it again, as below |
| `no such file or directory`, in any form | the file was deleted or moved during the run | nothing, the next run is fine |
| `permission denied` | the file belongs to root, such as `.viminfo` after a `sudo vim` | take ownership of it, or leave it out |
| another one | for example a mounted view of something else | leave it out |

Don't give the profile a `status-file`: with one, more than 64 KiB of error output hangs a run for good (resticprofile
issue 731, open in 0.35.0).

## Full Disk Access belongs to the signed copy

macOS checks the access of the program a launchd job starts, and the programs it starts inherit it, so restic
needs none of its own. macOS knows the copy by its path, its identifier and its certificate, so a new version
signed the same way keeps the access (tested on macOS 27.2).

After the first run, grant it in System Settings, Privacy & Security, Full Disk Access: click +, press
Cmd-Shift-G, enter the copy's path, and confirm. `tccutil` can't take it away from a program outside an app:
remove it in System Settings.

Never put an unsigned resticprofile at the copy's path, even once: macOS then switches its access off, for
signed copies too, until someone switches it on again in System Settings. `sign-resticprofile` signs a new
version beside the copy, checks its signature against the certificate, and only then moves it into place. If
any step fails, the old copy stays.

## topgrade signs each new version

The role writes `topgrade.d/restic-backup.toml`, a `[post_commands]` entry that runs `sign-resticprofile` after
every topgrade run. The script does nothing when Homebrew's resticprofile hasn't changed. If it fails, topgrade
ends "with errors". What topgrade 18.0.0 does with the file:
- It reads every file in `topgrade.d`, so the role keeps no backup copy there.
- A file there that doesn't parse makes topgrade drop its whole configuration, the dotfiles' included, and run
  on its defaults. The role checks the file parses before writing it.
- A linked `topgrade.d` belongs to something else, such as a dotfiles checkout, so the role stops rather than
  write into it.

An upgrade by `brew upgrade` alone leaves the copy on the old version until the next topgrade run. The backup
keeps working meanwhile.

## Local Network

macOS takes a program's Local Network permission away whenever it changes, signed or not (signing test, macOS
27.2). So the backup reaches everything by tailnet name, which never needs the permission.

## It runs where Ansible runs

`ansible_connection=local` means the machine running Ansible. The first task stops the play anywhere but macOS,
for example on claude-01.

## Upgrades

`state: present` installs restic and resticprofile and never upgrades them. topgrade does that, then signs.

## What could take the access away

- Anything running as you could change resticprofile's settings to run its own commands, and get the access
  that way [I].
- Apple could refuse Full Disk Access to programs signed with a homemade certificate, or to programs outside an
  app. The backup would then fail loudly. After the Mac's update to 27.3 the access is removed and granted again
  to find out. If that fails, a Mac app built as an Xcode project replaces this
  (`research/mac-backup/mac-file-access.md`).

## The test

`tests/test.yml` runs `tasks/jobs.yaml` of the real role against a scratch folder, with stand-ins for `launchctl`, `pgrep` and
the signed copy. It covers when the jobs are made and made anew, that nothing is made anew without a reason, that taking them
away unloads each loaded job before its file goes, that a backup in progress stops the run before anything is changed, that a job file
without a loaded job goes too, that the files stay when launchd doesn't let go, and that the part does nothing when a
playbook's condition skips it. `tests/case.yml` refuses to run with a path outside the scratch folder, and the test's two
backups have names of their own, so that a call which got past the stand-ins would find no job of that name.

Not in it: `tasks/setup.yaml`, and everything real about launchd and resticprofile. Its last case waits about 40 seconds.

```
cd ansible
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/restic_client_macos/tests/inventory roles/restic_client_macos/tests/test.yml
```
