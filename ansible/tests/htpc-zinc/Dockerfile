# What stands in for htpc-01: Fedora with systemd and htpc-01's own Podman version, whose generator reads the unit there, and the llama-swap of
# files/htpc-01/zinc/Containerfile.
# - Python 3.14, because ansible-core 2.21 can't use Fedora 45's own 3.15. htpc-01 has the same problem and the same way out
#   (host_vars/htpc-01/vars.yaml).
# - gawk and pgrep, which htpc-01 has.
FROM quay.io/podman/stable:v6.2.1
RUN dnf install --assumeyes --quiet python3.14 gawk procps-ng
ARG TARGETARCH
RUN set -eu; cd /tmp; \
    case $TARGETARCH in arm64) sum=ed4c1702f53990f57896dbbee9df58a8fc7ecd8a945a55461ed4bbb4f6401778 ;; amd64) sum=925c5e968328aecf528eaf6a418e928119f6e821b709b328f953d1896dc325ac ;; esac; \
    curl -fsSL -o l.tgz https://github.com/mostlygeek/llama-swap/releases/download/v287/llama-swap_287_linux_$TARGETARCH.tar.gz; \
    echo "$sum  l.tgz" | sha256sum --check; tar -xzf l.tgz -C /usr/local/bin llama-swap; rm l.tgz
ENTRYPOINT ["/sbin/init"]
