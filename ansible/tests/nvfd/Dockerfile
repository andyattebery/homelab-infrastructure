# The machine that stands in for media-01: its Ubuntu release, with systemd, python3 for Ansible, sudo, and a compiler for
# the stand-in library.
FROM ubuntu:26.04
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        ca-certificates dbus gcc libc6-dev python3 sudo systemd systemd-sysv \
    && rm -rf /var/lib/apt/lists/*
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
