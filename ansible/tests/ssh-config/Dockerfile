# A machine with ssh, and Python for Ansible. Docker keeps the image, so only the first run downloads anything.
FROM ubuntu:26.04
RUN apt-get -qq update && apt-get -qq install -y --no-install-recommends python3 openssh-client && rm -r /var/lib/apt/lists/*
