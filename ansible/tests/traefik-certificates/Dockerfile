# The machine that stands in for a host, with that host's Ubuntu release: each has another Python, and the script has to run on all of them.
ARG RELEASE
FROM ubuntu:${RELEASE}
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        ca-certificates curl docker-compose-v2 docker.io iptables openssh-server python3 sudo \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /run/sshd \
    && { ! id ubuntu || userdel --remove ubuntu; } \
    && useradd --create-home --uid 1000 --groups docker services \
    && echo 'services ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/services
VOLUME /var/lib/docker
CMD ["dockerd"]
