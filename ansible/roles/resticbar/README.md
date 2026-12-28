# resticbar

Installs ResticBar, the Mac's backup app (https://github.com/andyattebery/resticbar), from a fixed commit of its repo: Xcode
builds it, the owner's certificate signs it, and the role writes its settings and keys. The app starts restic for each
backup, shows what the backups are doing in the menu bar, and holds the Full Disk Access.

## Status: Production

## Inputs

Required:
- `resticbar_version`. A full commit id of the app's repo, 40 characters. A short id or a branch name stops the run at its
  first task: the role decides by this value whether to build.
- `resticbar_scheduled`. `false` writes every set without a schedule: its launchd job is loaded and no clock starts it.
  `true` gives each set the schedule it has in `resticbar_sets`. **True while another program is scheduled for the same
  backups means two backups of everything at every start.**
- `resticbar_repository`. The repository's address with its login, as restic takes it, such as
  `rest:http://<user>:<password>@<host>:8000/<user>/`. The repository has to exist. If it's wrong, every backup fails, after
  the 15 minutes restic keeps trying.
- `resticbar_password`. The password that encrypts the backups. If it's wrong, every backup ends with "the repository's
  password is wrong".
- `resticbar_sets`. What is backed up together, each with:
  - `name`, in small letters, digits and hyphens. It is part of the launchd job's label and of file names.
  - `title`, what the menu shows.
  - `paths`. `~` is the home folder. A path that doesn't exist makes the app refuse the settings, and the run stops at
    "Check the settings with the app itself".
  - `schedule`, in the app's form: a list of entries with any of `minute`, `hour`, `day`, `weekday` and `month`. Also
    needed while `resticbar_scheduled` is false, so that the change to true is that one variable.
  - `exclude_files`, default none: names from `resticbar_exclude_files`.
  - `skip_cloud_only_files`, default `true`. False downloads every file that is only in iCloud.

Optional:
- `resticbar_repo`, default `https://github.com/andyattebery/resticbar.git`. Cloned without the user's own git settings.
  If it's wrong, or GitHub isn't reached, the run stops at the checkout, before anything on the Mac is replaced.
- `resticbar_install_dir`, default `/Applications`. The app's Full Disk Access belongs to its identifier and its
  certificate, not to this folder. After a change the app at the old place stays, and its job files name it until the
  app at the new place has written them anew.
- `resticbar_work_dir`, default `{{ ansible_facts['user_dir'] }}/Library/Caches/resticbar-install`. The role's checkout of
  the app's repo, and the build folder. In a folder that a backup reads, every build's files end up in that backup, and a
  build during a backup can fail it. Xcode also fills and empties its own cache during a build,
  `~/Library/Developer/Xcode/DerivedData`, which no variable moves: don't run the role while a backup of the home folder
  runs, unless that backup leaves the cache out.
- `resticbar_developer_dir`, default `/Applications/Xcode.app/Contents/Developer`. If it's wrong, the run stops at "Check
  that Xcode is installed".
- `resticbar_path`, default `/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin`. Where the role finds xcodegen, git,
  xcodebuild, codesign, security, launchctl, ditto, pgrep, kill and open. A program that isn't found there stops the run at
  its task. Homebrew is found by Ansible's own module, not through this.
- `resticbar_signing_identity`, default `Mac backup signing`, and `resticbar_signing_certificate_days`, default `3650`. The
  certificate in the login keychain that signs the app. If none has the name, the role makes one. A different certificate
  means granting Full Disk Access again.
- `resticbar_bundle_identifier`, default `io.github.andyattebery.resticbar`. The app's code fixes it. Another value fails
  the signature check.
- `resticbar_force_install`, default `false`. True builds and installs although this commit is installed. Left true, every
  run unloads the jobs, which stops a backup in progress.
- `resticbar_restic_path`, default `/opt/homebrew/bin/restic`. If it's wrong, the app refuses the settings.
- `resticbar_host`, default `{{ inventory_hostname }}`. The name the backups are stored under. After a change restic sees no
  earlier backup: the next run reads every file again, and a cleanup counts the old backups apart.
- `resticbar_lock_wait_minutes`, default `360`. How long a backup waits for a repository that something else has locked,
  before it fails. Too short, a backup fails while the repository's cleanup or check runs.
- `resticbar_exclude_files`, default `[]`, so everything is backed up. Lists of what is left out, each with a `name` and
  `patterns`: paths in the home folder, each with everything below it. They are restic patterns: `*`, `?` and `[` are
  wildcards. The names `secrets`, `state` and `installed-version` are the role's own. A list whose name leaves the variable
  stays on disk, unused.
- `resticbar_pause_choices_days`, default `[1, 3, 7]`. The lengths the menu offers for a pause: whole days from 1 to 365.
  The menu has a field for any other length too.
- `resticbar_open_at_login`, default `true`. False, the menu bar item has to be opened by hand after a login. The backups
  run without it, and a failure still reaches the phone.
- `resticbar_apples_own_folders`, default `[]`. Folders below `~/Library` whose files count as Apple's own when macOS
  keeps them closed to every other program: the app names such a file in its menu and doesn't count the backup as failed.
  Besides the places the app knows by itself. Each starts with `~/Library/` and has no wildcard. A folder that holds the
  user's own files there would hide that one of them can't be backed up.
- The three services. Each is on with all of its values and off with none of them; some of them stops the run at its
  first tasks.
  - `resticbar_healthchecks_url`, `resticbar_healthchecks_api_key`, `resticbar_healthchecks_checks`: the menu's line for the
    jobs on the repository's side. Off, the menu has no such line.
  - `resticbar_grafana_url`, `resticbar_grafana_token`, `resticbar_grafana_matchers`, and
    `resticbar_grafana_silence_margin_minutes`, default `120`: a pause also silences the alerts the matchers name, until
    that long after the pause's end. Off, a pause only stops the backups, and an alert on missing backups fires during a
    long one. With a margin too short, that alert can fire before the first backup after a pause has arrived.
  A key that the service refuses isn't found by the role: the app says so, in its menu or its log, when it first uses it.
  - `resticbar_pushover_token`, `resticbar_pushover_user_key`: a failed backup reaches the phone. Off, it shows only on the
    Mac.
- `resticbar_support_dir`, `resticbar_launch_agents_dir` and `resticbar_launchd_domain`. The app reads only the default
  places. The variables exist for the role's test: another value on a real Mac writes files the app never reads.

## Example

From the Mac's playbook:

```yaml
- name: Configure resticbar
  ansible.builtin.import_role:
    name: resticbar
  vars:
    resticbar_version: 4d50184c63592b0a5f1be0c96fb52c1555f0bb8d
    resticbar_scheduled: "{{ mac_backup_scheduler == 'resticbar' }}"
    resticbar_repository: "{{ mac_backup_repository }}"
    resticbar_password: "{{ restic_client_macos_password }}"
    resticbar_exclude_files:
      - name: excludes
        patterns: "{{ mac_backup_excludes }}"
      - name: excludes-separate
        patterns:
          - Library/Containers
    resticbar_sets:
      - name: home
        title: Home
        paths: ["~"]
        exclude_files: [excludes, excludes-separate]
        schedule:
          - minute: 0
      - name: containers
        title: Containers
        paths: ["~/Library/Containers"]
        exclude_files: [excludes]
        schedule:
          - hour: 12
            minute: 30
    resticbar_healthchecks_url: "https://healthchecks.{{ tailscale_tailnet }}"
    resticbar_healthchecks_api_key: "{{ healthchecks_readonly_api_key }}"
    resticbar_healthchecks_checks:
      - "{{ inventory_hostname }}-backup-cleanup"
      - "{{ inventory_hostname }}-backup-test-restore"
      - "{{ inventory_hostname }}-backup-read-data"
    resticbar_grafana_url: "https://grafana.{{ tailscale_tailnet }}"
    resticbar_grafana_matchers:
      - name: __alert_rule_uid__
        value: restic-backup-stale
        isRegex: false
        isEqual: true
    resticbar_pushover_user_key: "{{ pushover_user_key }}"
```

`resticbar_grafana_token` and `resticbar_pushover_token` come from the host's variables, and so does `mac_backup_scheduler`,
which says whether this app or another program has the backups' start times.

## What a run does

1. Checks the inputs, that this is a Mac with Xcode, installs XcodeGen and restic with Homebrew, and makes the certificate
   if none has the name.
2. Decides whether to build: when the commit or the certificate differs from what `installed-version` in the app's folder
   says, when the app isn't there, or when `resticbar_force_install` is true.
3. If so: checks the commit out into its own folder, empties the build folder, has XcodeGen write the Xcode project and
   Xcode build and sign the app, and checks the signature of the app and of the helper inside it. Then it unloads the
   app's launchd jobs, quits the menu bar item, replaces the app, and checks both signatures again.
4. Always: writes the keys, the lists of what's left out and the settings, has the app check the settings and write its
   launchd job files, looks that no job file has a start time while `resticbar_scheduled` is false, has the app load the
   jobs, and opens the menu bar item if it isn't running.

A run that changes nothing starts no build and touches no job.

## Never two schedulers

A launchd job file that exists is loaded at the next login, and when the app's switch in System Settings' Background App
Activity list goes on, whoever wrote the file and whether or not it was ever loaded. So a set that no clock may start has no
schedule in its file, and that is what `resticbar_scheduled: false` writes: the job is loaded and has no start time.

What still starts such a set: "Back Up Now" in the menu, and the end of a pause, also one that runs out by itself.

The role doesn't take the app's word for it. After the app has written its job files, and while `resticbar_scheduled` is
false, a job file with `StartCalendarInterval`, `StartInterval`, `RunAtLoad` or `KeepAlive` is unloaded and removed, and
the run stops: that commit of the app can't keep a set without a schedule.

## Replacing the app

Replaced while its jobs are loaded, launchd can refuse each job's first start afterwards, and nothing says so. So the role
unloads the jobs first, with `launchctl bootout` for each job file of the app, and the app loads them again after the
install. It doesn't use the app's own `jobs unload` for the first half: that command needs a settings file that the
installed version accepts, which a new version's settings can't promise.

Unloading stops a backup in progress. That is no loss: the next one uses what was already stored.

If a run stops after the unload, `tasks/reload.yaml` loads the jobs that this run had unloaded, opens the menu bar item
if this run had quit it, and says which jobs are still not loaded. With settings the app refuses, each backup then says
so itself, in the menu and as a notification, where an unloaded job would say nothing.

The note of the installed version is removed before the old app is, so a copy that stops half-way is installed again by
the next run.

## Full Disk Access

The owner grants it to the app by hand, once, in System Settings, Privacy & Security, Full Disk Access. macOS has no way
to grant it from a script. It belongs to the app's identifier and certificate, so it lasts through a new build and a new
restic. `tccutil reset SystemPolicyAllFiles <identifier>` takes it away.

Three places in System Settings hold rows of the installed app, and all of them stay switched on: `ResticBar` under Full
Disk Access, `ResticBar` under Notifications, and in the Background App Activity list `ResticBar` and one
`resticbar-helper` for each backup. A `resticbar-helper` that is switched off there takes its backup's job away from
launchd, and no clock or click starts it until it is switched on again.

## The settings and the keys

In the app's folder, `~/Library/Application Support/ResticBar`, readable only by the user:
- `settings.json`, the settings. They name the files below and hold no key.
- `secrets/`, each key in a file of its own: `repository` (the address with its login), `password`, and for each service
  that is on `healthchecks-key`, `grafana-token`, `pushover-token` and `pushover-user`. A file is written only when its
  content changes. The app counts a Pushover key file that was written anew as the end of a refusal by Pushover.
- one file for each entry of `resticbar_exclude_files`, under its name.
- `installed-version`, the commit and the certificate of the app that is installed.

A key the app doesn't know, or one it misses, makes the whole settings file wrong, and no set is backed up until it is
right. So the run stops at "Check the settings with the app itself", with the app's own list of what is wrong. The wrong
file stays on disk until the next good run, and the app says so in its menu meanwhile.

The app's `state` folder is in the same place. A list of what is left out should name it, if the home folder is backed up:
during a backup the app rewrites a file there twice a second, and a file that vanishes while restic lists its folder makes
restic count the run as failed.

## When a run fails

| Where it stops | What is true then | What to do |
|---|---|---|
| the build, or the signature check of the built app | nothing on the Mac was replaced or unloaded | read the task's output, correct, run again |
| "Check the settings with the app itself" | the app is installed and the settings on disk are wrong. Jobs that were there are loaded again | its lines say what is wrong. Correct the inputs and run again |
| "Have the app load its jobs", with "launchd refused to load" | the job is switched off in System Settings' Background App Activity list. Or its file changed while its backup was running: the app waits 5 seconds for a job to end, and a backup has 60 to stop | switch `resticbar-helper` on there, and macOS loads the jobs by itself. Or run again once the backup has ended |
| "Stop if a job file had a start time" | the pinned commit writes a start time for a set without a schedule. Those job files are removed and their jobs unloaded | pin a commit of the app that takes an empty schedule |
| "Copy the built app into place" | no app is installed, the jobs this run unloaded are loaded again, and they find no helper to start | run again: without a note of the installed version, the next run builds and installs |
| "Wait until launchd has let go of them" | a job didn't end in 90 seconds | look for a restic that hangs, and run again |

## It runs where Ansible runs

`ansible_connection=local` means the machine running Ansible. `prerequisites.yaml` stops the play anywhere but macOS.

## The test

`tests/test.yml` runs `assert.yaml` and `deploy.yaml` of the real role against a scratch folder, with a stand-in for every
program the role starts and for the app's helper. It covers what the role decides and in which order: when it builds, that
nothing is unloaded or replaced before the built app's signatures check, unload before replace and load after, what a
stopped run puts back, that a job file with a start time stops a run where none may be, the settings for each choice, the
modes of the files with keys, and that no key shows in a run's output. `tests/case.yml` refuses to run with a path outside
the scratch folder.

Not in it: `prerequisites.yaml`, the two waits (for launchd to let go of a job, and for the menu bar item to quit), and
everything real about Xcode, codesign and launchd.

```
cd ansible
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/resticbar/tests/inventory roles/resticbar/tests/test.yml
```
