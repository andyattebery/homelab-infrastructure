# Stands in for a Debian 13 host: systemd, python3 for Ansible, and smartmontools. The Beszel role restarts the agent when it
# installs smartmontools, which would hide an agent left on its old program.
FROM debian:13
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        ca-certificates dbus python3 python3-apt smartmontools sudo systemd systemd-sysv \
    && rm -rf /var/lib/apt/lists/*
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
