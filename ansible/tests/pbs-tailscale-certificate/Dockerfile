# Stands in for a Debian 13 machine with Proxmox Backup Server: systemd, python3 for Ansible and for PBS's web server, openssl for the
# certificates, and procps for the /bin/kill in PBS's unit.
FROM debian:13
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        dbus openssl procps python3 systemd systemd-sysv \
    && rm -rf /var/lib/apt/lists/*
COPY --chmod=0755 tailscale proxmox-backup-manager /usr/bin/
COPY proxy.py /usr/local/lib/proxy.py
COPY proxmox-backup-proxy.service /etc/systemd/system/
# What PBS makes for itself when it is installed, with PBS's owner and mode.
RUN mkdir /var/lib/tailscale \
    && install -d -o backup -g backup -m 0700 /etc/proxmox-backup && cd /etc/proxmox-backup \
    && openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj /CN=pbs-a.tail.test -keyout proxy.key -out proxy.pem \
    && chown root:backup proxy.key proxy.pem && chmod 0640 proxy.key proxy.pem \
    && systemctl enable proxmox-backup-proxy.service
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
