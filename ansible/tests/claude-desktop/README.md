# claude-desktop harness

The roles that keep the Claude desktop app running where nobody sits, on an Ubuntu 26.04 container with systemd: `sway_headless_wayland_session` with
`software_rendering`, `wayvnc`, `firefox` and `claude_desktop`. It installs the real app from Anthropic's repository. Nobody signs in.

## Running it

```
cd ansible
tests/claude-desktop/run.sh          # both parts, side by side
tests/claude-desktop/run.sh fresh    # one part, with its lines as they come
```

It needs Docker and the internet. The first run downloads the app three times (190 MB each) and takes about seven minutes. Later ones take about three, with the
packages from two Docker volumes, `claude-desktop-test-apt-fresh` and `claude-desktop-test-apt-upgrade`, which can be deleted at any time. `out/` keeps both parts'
output, Ansible's, and `screen.png`.

**Look at `out/screen.png`.** The check only sees that there is a picture. It has to show the app's window, "Claude for Linux", and Firefox beside it.

## The checks

| Part | Check | What it catches |
| --- | --- | --- |
| fresh | Without a TPM the role stops, before it installs the app | An app that signs itself out every day or two |
| fresh | The roles run, and a second run changes nothing | A role that never settles |
| fresh | The units have no mistakes | A misspelt or misquoted line in a unit |
| fresh | All five units are up, and the screen at the first try | A screen that needs a GPU after all |
| fresh | The keyring is open, with nobody logged in | A keyring that waits for a password nobody can type |
| fresh | The viewer answers its own account, on 127.0.0.1 only, and through ssh. It refuses root and an ordinary account, also when its firewall rule is loaded again or its file is broken, and doesn't start without the rule | A viewer that is off, or open to the network or to everything on the machine |
| fresh | One apt source for the app, and Mozilla's Firefox | A second source for one repository, which stops apt; Ubuntu's snap, which needs snapd |
| fresh | No other account gets a keyring | gnome-keyring's own units, running for every account on the machine |
| fresh | The app stays up and never says that it can't keep a sign-in | An app that asks for a sign-in at every start |
| fresh | A `claude://` link reaches the app that runs, and a web link opens Firefox | A sign-in that opens no page, or never gets back to the app |
| fresh | The memory limit holds for every process of the app. Over it the app is ended, and starts again | A limit that covers half the app, because the app leaves its unit |
| fresh | A TPM that the account can't open stops the role, and one that it can doesn't. `/dev/null`'s twin stands in for it | A check that always says no, as with Ubuntu 26.04's `test -r` |
| fresh | After a reboot all of it is up again, the viewer's firewall rule included | A part that needs a login to start |
| fresh | Without the keyring the app does say it | A log line with new wording, which would make the check above mean nothing |
| upgrade | An upgrade by apt restarts the app once, on the new version, and ends what the old one had started | An app that runs on replaced files or restarts in a loop; leftovers that add up |

## What it can't show

- **Whether claude.ai accepts the machine:** its sign-in, its TPM. That takes a person and a real machine.
- **Whether the built-in browser works,** which needs a sign-in.
- **AppArmor.** The app's package writes a profile that lets its sandbox work on Ubuntu, and a container doesn't load it.
