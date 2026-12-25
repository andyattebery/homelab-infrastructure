# Stands in for the Debian 13 machine that keeps the repository: systemd, python3 for Ansible, and what the roles would install, so that
# a run doesn't wait for apt.
FROM debian:13
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        ca-certificates curl dbus python3 python3-apt python3-bcrypt python3-passlib restic-rest-server systemd systemd-sysv
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
