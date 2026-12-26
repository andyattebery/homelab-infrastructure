# Stands in for a server before these roles: Ubuntu 26.04 with systemd, and the few packages a host's own playbook puts there.
# docker-clean would delete every package right after it is installed. run.sh keeps them for the next run.
FROM ubuntu:26.04
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        acl ca-certificates dbus dbus-user-session gnupg iproute2 libpam-systemd openssh-server python3 python3-apt python3-debian sudo systemd systemd-sysv \
    && rm -rf /var/lib/apt/lists/* /etc/apt/apt.conf.d/docker-clean
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
