# A machine of one Debian or Ubuntu release: systemd, D-Bus, logins through PAM, and Python for Ansible.
ARG IMAGE
FROM ${IMAGE}
ARG PACKAGES=locales
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        dbus python3 python3-apt systemd systemd-sysv ${PACKAGES}
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
