#!/bin/sh
# Has Proxmox Backup Server serve the certificate that Tailscale has for this machine.
# Installed by the Ansible role pbs_tailscale_certificate, whose timer runs it.
#
#   pbs-tailscale-certificate <the machine's name on the tailnet> <how long it has to be valid, such as 720h>
set -eu
umask 077
pbs=/etc/proxmox-backup
# In PBS's own folder, so that finished files only have to be moved. A full disk or a power cut before that leaves the old ones as they are.
new=$(mktemp -d "$pbs/.tailscale.XXXXXX")
trap 'rm -r "$new"' EXIT
trap 'exit 1' HUP INT TERM

fingerprint() { openssl x509 -noout -fingerprint -sha256 2>/dev/null; }
# What PBS's web server gives out right now. Empty if it doesn't answer.
served() { timeout 10 openssl s_client -connect localhost:8007 </dev/null 2>/dev/null | fingerprint || true; }

# With less than that left, Tailscale gets a new one before this returns. Otherwise this is the one that it keeps.
tailscale cert --min-validity "$2" --cert-file "$new/proxy.pem" --key-file "$new/proxy.key" "$1"
wanted=$(fingerprint <"$new/proxy.pem")

if [ "$(served)" = "$wanted" ]; then
    echo "PBS already serves this certificate."
    exit 0
fi

# A reload would end a garbage collection, a verification, and any proxmox-backup-manager that waits for a task. So while a task is running, PBS
# keeps its certificate, and the timer tries again. The files stay, too: proxmox-backup-manager trusts only the certificate in proxy.pem.
state=$(systemctl is-active proxmox-backup-proxy.service) || true
if [ "$state" != inactive ] && [ "$state" != failed ]; then
    if ! tasks=$(proxmox-backup-manager task list --output-format json); then
        echo "PBS doesn't say what is running, so it keeps its certificate. Once nothing is, restart proxmox-backup-proxy." >&2
        exit 1
    fi
    if [ "$tasks" != "[]" ]; then
        echo "PBS keeps its certificate until these tasks are done: $tasks"
        exit 0
    fi
fi

# Tailscale writes a key that only root can read, and PBS's web server runs as the user backup. This is the owner and mode that PBS gives its
# own files.
chown root:backup "$new/proxy.key" "$new/proxy.pem"
chmod 0640 "$new/proxy.key" "$new/proxy.pem"
mv "$new/proxy.key" "$new/proxy.pem" "$pbs/"
if [ "$state" = inactive ]; then
    echo "PBS was stopped. It serves this certificate once it is started."
    exit 0
fi

systemctl reload-or-restart proxmox-backup-proxy.service
for _ in $(seq 30); do
    if [ "$(served)" = "$wanted" ]; then
        echo "PBS has a new certificate."
        exit 0
    fi
    sleep 1
done
echo "PBS doesn't serve the new certificate. journalctl -u proxmox-backup-proxy may say why." >&2
exit 1
