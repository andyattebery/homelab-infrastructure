# resticbar

Installs ResticBar, the Mac's backup app (https://github.com/andyattebery/resticbar), from a fixed commit of its repo: Xcode
builds it, the owner's certificate signs it, and the role hands it its settings and keys. The app starts restic for each
backup, shows what the backups are doing in the menu bar, and holds the Full Disk Access. From the commit of the restore window on
(version 0.5.0), "Browse Backups" in its menu opens a window with every backup and its folders, from which files are restored into a new
folder under `~/Restored`. From version 0.6.0 on that window also searches one backup or all of them by name, and shows a file in
Quick Look before it is restored.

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
- `resticbar_password`. The password that encrypts the backups. If it's wrong, every backup ends with "incorrect
  repository password".
- `resticbar_sets`. What is backed up together, each with:
  - `name`, in small letters, digits and hyphens. It is part of the launchd job's label and of file names.
  - `title`, what the menu shows.
  - `paths`. `~` is the home folder. A path that doesn't exist makes the app refuse the settings, and the run stops
    before anything is replaced. One that goes missing later fails that set's backups only.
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
  the app's repo, the build folder, and the old app while a new one is installed. On the same volume as
  `resticbar_install_dir`, the app is replaced by two moves. On another, macOS copies it, and a copy can stop half-way. In a
  folder that a backup reads, every build's files end up in that backup, and a build during a backup can fail it. Xcode also
  fills and empties its own cache during a build, `~/Library/Developer/Xcode/DerivedData`, which no variable moves: don't run
  the role while a backup of the home folder runs, unless that backup leaves the cache out.
- `resticbar_developer_dir`, default `/Applications/Xcode.app/Contents/Developer`. If it's wrong, the run stops at "Check
  that Xcode is installed".
- `resticbar_path`, default `/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin`. Where the role finds xcodegen, git,
  xcodebuild, codesign, security, launchctl, mv, pgrep, kill and open. A program that isn't found there stops the run at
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
  "Other…" opens a window for any other length.
- `resticbar_open_at_login`, default `true`. False, the menu bar item has to be opened by hand after a login. The backups
  run without it, and a failure still reaches the phone.
- `resticbar_apples_own_folders`, default `[]`. Folders below `~/Library` whose files count as Apple's own when macOS
  keeps them closed to every other program: the app names such a file in its menu and doesn't count the backup as failed.
  Besides the places the app knows by itself. Each starts with `~/Library/` and has no wildcard. A folder that holds the
  user's own files there would hide that one of them can't be backed up.
- `resticbar_ping_urls`, default `{}`. A set's name to its ping URL: an address that a monitoring service such as Healthchecks gives
  for one check. The app calls it after each successful backup of that set, and at no other time. The service then tells you when
  the calls stop, also in a long pause, unless `resticbar_pause_script` tells it. A set without one is backed up all the same, and
  nobody hears when the app itself stops. Each set needs a check of its own: with one for all, the set that runs most often hides the others. Each address
  is `https` and has no `#`; another one, or a name that isn't in `resticbar_sets`, stops the run at its first tasks. The role can't
  tell whether there is a check behind an address: the app's log and its settings window say so after the next backup.
  The settings are handed over as the keys are, with `no_log` and `ansible_pipelining`, since they hold these URLs.
- `resticbar_pause_script`, default `""`, so none. A program that the app runs when a pause starts, as `<script> paused <the pause's
  end, 2027-01-08T15:00:00Z>`, and when it ends, as `<script> resumed`: for telling whatever watches the backups that they are missing
  on purpose. It has to be there and be executable before the role runs, and neither it nor its folder may be writable for anybody but
  you, or the app refuses the settings. It runs without the app's Full Disk Access, and gets 60 seconds. If it
  ends with anything but 0, the app shows the last line it printed and doesn't run it again.
- `resticbar_pushover_token`, `resticbar_pushover_user_key`, default `""`: a failed backup reaches the phone. Without them it shows
  only on the Mac. One without the other stops the run at its first tasks. A key that Pushover refuses isn't found by the role: the
  app says so in its menu or its log.
- `resticbar_services_off`, default `[]`. `[pushover]` has Pushover off though its two values are there: the app gets neither, and to
  switch it on in the window they have to be typed there. Another name stops the run.
- `resticbar_support_dir`, `resticbar_launch_agents_dir` and `resticbar_launchd_domain`. The app reads only the default
  places. The variables exist for the role's test: another value on a real Mac writes files the app never reads.

## Example

From the Mac's playbook:

```yaml
- name: Configure resticbar
  ansible.builtin.import_role:
    name: resticbar
  vars:
    resticbar_version: 96cc8064c6330bf6393489cae7cbb32c47844afa
    resticbar_scheduled: "{{ mac_backup_scheduler == 'resticbar' }}"
    resticbar_repository: "{{ mac_backup_repository }}"
    resticbar_password: "{{ restic_client_macos_password }}"
    resticbar_pushover_user_key: "{{ pushover_user_key }}"
    resticbar_ping_urls:
      home: "{{ restic_client_macos_healthchecks_ping_url }}"
      containers: "https://healthchecks.{{ tailscale_tailnet }}/ping/{{ healthchecks_checks_uuids['macbook-pro-01-containers'] }}"
```

And from the host's variables, in a file of their own, what can be changed in the app's settings window:

```yaml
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

resticbar_pause_script: "~/.local/bin/backup-pause"
```

`resticbar_pushover_token` comes from the host's variables too, and so does `mac_backup_scheduler`, which says whether this app or
another program has the backups' start times. `healthchecks_checks_uuids` is a fact that `roles/healthchecks_checks` sets earlier in
the same play. In a run without that role the sets get no ping URL, and the app calls none until the next run with it.

## What a run does

1. Checks the inputs, that this is a Mac with Xcode, installs XcodeGen and restic with Homebrew, and makes the certificate
   if none has the name.
2. Decides whether to build: when the commit or the certificate differs from what `installed-version` in the app's folder
   says, when the app isn't there, or when `resticbar_force_install` is true.
3. If so: checks the commit out into its own folder, empties the build folder, has XcodeGen write the Xcode project and
   Xcode build and sign the app, and checks the signature of the app and of the helper inside it.
4. Always: writes the lists of what's left out.
5. Only with a new build: has the built app check the new settings, and say if the keychain is locked. Then it unloads the
   app's launchd jobs, quits the menu bar item, puts the old app aside, the new one in its place, and checks both signatures
   again.
6. Always: has the app save the keys and the settings, and read them back.
7. Only with a new build: notes the version, and deletes the old app.
8. Always: has the app write its launchd job files, looks that no job file has a start time while `resticbar_scheduled` is
   false, has the app load the jobs, and opens the menu bar item if it isn't running.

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
install. It doesn't use the app's own `jobs unload` for the first half: that command needs settings that the installed
version accepts, which a new version's settings can't promise.

Unloading stops a backup in progress. That is no loss: the next one uses what was already stored.

**The old app is put aside, not deleted,** in `replaced` in the work folder, until the new one has read its settings and its
keys. If a run stops before that, `tasks/reload.yaml` moves it back, and the backups go on with it.

**One case in which the new app stays:** it has already changed a key. macOS gives a key only to the build that saved it, so
the old app couldn't read it any more. Each backup then fails and says so itself, in the menu and as a notification, where an
unloaded job would say nothing. The keys are saved before the settings, so an app that comes back finds the settings it
knows.

After any run that stops, also one with nothing to install, `tasks/reload.yaml` loads every job that isn't loaded and opens
the menu bar item if it isn't running, whichever run took them away. Its last task says which app is in its place and which
jobs aren't loaded.

The note of the installed version is removed before the old app is moved, so a run that stops from there on is followed by one
that builds and installs again.

## Full Disk Access

The owner grants it to the app by hand, once, in System Settings, Privacy & Security, Full Disk Access. macOS has no way
to grant it from a script. It belongs to the app's identifier and certificate, so it lasts through a new build and a new
restic. `tccutil reset SystemPolicyAllFiles <identifier>` takes it away.

Three places in System Settings hold rows of the installed app, and all of them stay switched on: `ResticBar` under Full
Disk Access, `ResticBar` under Notifications, and in the Background App Activity list `ResticBar` and one
`resticbar-helper` for each backup. A `resticbar-helper` that is switched off there takes its backup's job away from
launchd, and no clock or click starts it until it is switched on again.

## The settings and the keys

**The settings are in the Mac's preferences,** under the app's identifier. The role hands them to the app as JSON, on the
input of `resticbar-helper settings write`. The app checks them and saves nothing if one thing is wrong, so wrong settings
never replace right ones: a key it doesn't know, or one it misses, is a mistake too. The run then stops with the app's own
list of what is wrong.

**Whoever saved last wins.** Nearly all of it can be changed in the app's settings window, the lists of what is left out
too. Each run puts the playbook's values back over that, and says which:
- "Say which settings this run changed or put back" lists them as `changed: <key>` and `removed: <key>`;
- "Say which backups this run removed" names a backup that was added in the window: the run takes its job away. Its backups
  stay in the repository;
- a list is written anew by "Write the lists of what's left out", which names the file.

The window doesn't say what differs from the last run's values. The script in "Keeping what was changed in the window" does, with
`--dry-run`.

**The keys are in the login keychain,** as four items named "ResticBar: …": the repository's address with its login, its
password, and Pushover's two keys. The role hands them over the same way, to `resticbar-helper secrets write`. The app saves
what it can't read or what differs, and removes what isn't handed over, so with Pushover off its keys aren't there.
- macOS gives an item only to the exact build that saved it. So after every install the new app can't read one of them, and
  saves all of them anew. An app that was installed any other way than by this role can't back up.
- On their way no key is in a file, in a program's arguments or in the run's output, however verbose. For that the task has
  `no_log`, and `ansible_pipelining`: without it Ansible writes a module's arguments into a file under `~/.ansible/tmp` for as
  long as the task runs. **`ANSIBLE_KEEP_REMOTE_FILES` switches pipelining off:** never set it for this role.
- The app never lets macOS ask for the keychain's password. Where the keychain is locked, as over ssh, the run stops before
  anything is replaced.

An app before 0.3.0 had both in files, `settings.json` and `secrets/` in the app's folder, and one before 0.7.0 has a file
`state/silence.lock`. The role removes them once the app has read everything back from the preferences and the keychain.

In the app's folder, `~/Library/Application Support/ResticBar`, readable only by the user:
- one file for each entry of `resticbar_exclude_files`, under its name: restic reads such a list from a file.
- `excluded-<set>`, the app's own: what was excluded in the window for one backup alone. It stays when a run removes it from the
  backup's lists, unused.
- `installed-version`, the commit and the certificate of the app that is installed.
- `state`, the app's own. It leaves that folder out of every backup by itself.

## Keeping what was changed in the window

`scripts/resticbar-changes.py` writes it into the file of host variables above, so that the next run keeps it. Run it on the
Mac, from `ansible/`:

```
.venv/bin/python scripts/resticbar-changes.py --dry-run
.venv/bin/python scripts/resticbar-changes.py
```

It asks the app what differs from what the last run handed it, edits that file line by line, and renders this role's
templates with the result. Its last line says whether the next run would still change anything in the app. The first form
writes nothing. It commits nothing either.

- **It names every value that is new in the file,** under "Would be public". Whoever commits the file asks the owner about
  each first: in the repo as it is, or as a variable from the vault.
- **It can't carry over a password or a key.** Those come from 1Password. It names the item: the owner puts the new value in
  there, and the vault is made anew, before the next run. Else that run puts the old one back.
- **It leaves alone** a value that was changed in the repo and in the window since the last run, and an entry of a list that is
  outside the home folder. It names each, and ends with exit code 1. A run of the playbook would put the repo's value over the
  window's: change it in one of the two by hand first.
- **Other changes of the repo's own stay,** also those that the script wrote earlier. So it can be run after each change, with
  no playbook run in between. An entry that it wrote and that is then taken back in the window has to be taken out by hand.
- **It never shows a ping URL or writes one:** the repo is public, and whoever knows one can report to its check. It names the backups
  whose URL was changed in the window. The next run puts back what `resticbar_ping_urls` says, so a check of another name goes into the
  host's `healthchecks_checks` and into the playbook.
- **Pushover that was switched off** gets into `resticbar_services_off`. The next run then takes its keys away from the app, and they
  have to be typed again to switch it on in the window.
- **A backup's folders, its coming and going, and `resticbar_host` are known elsewhere too:** whatever cleans up the
  repository and tests restores by folder, and the checks behind the ping URLs. The script lists those lines and changes none of
  them. A backup that was added in the window needs a check in the host's `healthchecks_checks` and its entry in
  `resticbar_ping_urls`, or nobody hears when it stops. The check of one that is gone alerts until it is deleted in Healthchecks.

Its test is `tests/resticbar-changes`.

## When a run fails

| Where it stops | What is true then | What to do |
|---|---|---|
| the build, or the signature check of the built app | nothing on the Mac was replaced or unloaded | read the task's output, correct, run again |
| "Check the new settings with the built app" | the same | its lines say what is wrong with the settings, or that the keychain is locked. Correct the inputs, or unlock it in Keychain Access, and run again |
| "Wait until launchd has let go of them" | the old app is in its place, and its jobs are loaded again. A job didn't end in 90 seconds | look for a restic that hangs, and run again |
| "Put the built app in its place", or the check of its signatures | the old app is back in its place, and its jobs are loaded again | read the task's output, and run again: the next run builds and installs |
| "Say which keys were saved, and stop if one wasn't" | the last task says which app is in its place. With the new one, each backup fails with "keychain couldn't be read" until a run gets through | its lines say which key, and why. Run again |
| any task that has the app save or load something, with "another program is changing ResticBar's settings" | a change in the app's window took over 70 seconds | run again |
| "Have the app check and save the settings" | the settings that were saved before still stand. After an install the new app is in its place with them | its lines say what is wrong. Correct the inputs and run again |
| "Check the settings and the keys with the app itself" | after an install the new app is in its place, and each backup fails with what this task said | run again |
| "Have the app load its jobs", with "launchd refused to load" | the job is switched off in System Settings' Background App Activity list. Or its backup didn't stop: the app waits 65 seconds for a job to end before it loads it anew | switch `resticbar-helper` on there, and macOS loads the jobs by itself. Or run again once the backup has ended, or click "Try Again" in the app's settings, beside the backup's schedule |
| "Stop if a job file had a start time" | the pinned commit writes a start time for a set without a schedule. Those job files are removed and their jobs unloaded | pin a commit of the app that takes an empty schedule |

**In two cases nothing on the Mac says that no backup runs:** launchd refused the jobs, or the run itself was killed after
"Unload the app's jobs", so that nothing was put back. The run's own end is what tells, and the checks behind the ping URLs, once their wait is over.
Run it again: the next run loads the jobs whether it gets through or not, and moves back an app that was left aside.

## It runs where Ansible runs

`ansible_connection=local` means the machine running Ansible. `prerequisites.yaml` stops the play anywhere but macOS.

## The test

`tests/test.yml` runs `assert.yaml` and `deploy.yaml` of the real role against a scratch folder, with a stand-in for every
program the role starts and for the app's helper. It covers what the role decides and in which order: when it builds, that
nothing is unloaded or replaced before the built app's signatures and the settings check, unload before replace and load
after, what a stopped run puts back and when the old app stays away, that a job file with a start time stops a run where none
may be, the settings for each choice, a ping URL that the run couldn't look up, Pushover that is off though its values are there, a
backup that the app removes, wrong inputs, and that no key shows in a run's output, in a file of Ansible's or in the list of the
running programs while it is handed over. `tests/case.yml` refuses to run with a path outside the scratch folder.

Not in it: `prerequisites.yaml`, the two waits (for launchd to let go of a job, and for the menu bar item to quit), and
everything real about Xcode, codesign, launchd, the preferences and the keychain.

```
cd ansible
ANSIBLE_VAULT_PASSWORD_FILE=tests/apt-sources/no-vault.sh \
  .venv/bin/ansible-playbook -i roles/resticbar/tests/inventory roles/resticbar/tests/test.yml
```
