#!/usr/bin/env sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# REPO_ROOT can be set to run against another repo; it's mounted at /work.
REPO_ROOT="${REPO_ROOT:-$(cd "$SCRIPT_DIR/../.." && pwd)}"

# Pinned Nix image, tracked in git and bumped by update.sh alongside flake.lock.
IMAGE="$(cat "$SCRIPT_DIR/nix-image" 2>/dev/null || echo 'nixos/nix:2.35.1')"

PLATFORM=""
STORE_VOL="nix-store"
TTY_FLAG=""
EXTRA_DOCKER_FLAGS=""
SSH_FLAGS=""

# Config goes through NIX_CONFIG, not /etc/nix/nix.conf: the image ships that file as a
# read-only symlink into the store, so it can't be appended to. This is the set verified
# to build in this container: flakes on, builds run as root rather than as the image's
# nixbld users, and no sandbox unless --sandbox is passed.
# nixos-raspberrypi's cache is declared in its flake's nixConfig, but that is NOT honoured
# automatically: accept-flake-config defaults to false and nix prompts instead. This wrapper
# ends in a non-interactive `sh -c`, so the prompt can't be answered and the substituter is
# silently skipped -- which means building the RPi vendor kernel from source. Stated here
# explicitly rather than via accept-flake-config so we trust one named cache, not whatever
# any flake happens to declare. See nix/docs/raspberry-pi.md.
NIX_CONFIG_LINES="experimental-features = nix-command flakes
build-users-group =
sandbox = false
extra-substituters = https://nixos-raspberrypi.cachix.org
extra-trusted-public-keys = nixos-raspberrypi.cachix.org-1:4iMO9LXa8BqhU+Rpg6LQKiGa2lsNh/j2oiYLNOQ5sPI="

while [ $# -gt 0 ]; do
  case "$1" in
    --x86)
      PLATFORM="--platform linux/amd64"
      STORE_VOL="nix-store-amd64"
      EXTRA_DOCKER_FLAGS="--security-opt seccomp=unconfined"
      # QEMU/Rosetta emulation trips nix's syscall filter.
      NIX_CONFIG_LINES="$NIX_CONFIG_LINES
filter-syscalls = false"
      shift
      ;;
    --ssh)
      # The caller's ~/.ssh, read-only: keys, known_hosts, config. ssh runs as root in here, so it refuses a
      # config file root doesn't own (claude-01's is root's: docs/claude-01.md), and it can't record a new
      # host's key, so that has to happen outside first (README, "Provisioning a new host").
      SSH_FLAGS="-v $HOME/.ssh:/root/.ssh:ro"
      # The agent: on macOS, the socket Docker Desktop and OrbStack forward. Elsewhere none, so ssh uses the
      # key files. claude-01 logs in with its own key, and an agent forwarded to it would hide whether that works.
      if [ "$(uname)" = Darwin ]; then
        SSH_FLAGS="$SSH_FLAGS -v /run/host-services/ssh-auth.sock:/agent.sock -e SSH_AUTH_SOCK=/agent.sock"
      fi
      shift
      ;;
    --sandbox)
      # Sandboxed builds, for whole-system builds such as build-image.sh. Unsandboxed, builds
      # run as root, so a builder that writes to $HOME creates /homeless-shelter and Nix then
      # refuses every later build in the run (NixOS/nix#8313). Everyday commands have not hit
      # that: their only local builds so far were deploy-rs and nh. The nixos/nix image
      # documents --privileged + sandbox = true for sandboxing; builds then run as its nixbld
      # users (the image ships 32). sandbox-fallback defaults to true, which would quietly
      # build unsandboxed if the sandbox cannot be set up -- off, so that fails instead.
      EXTRA_DOCKER_FLAGS="$EXTRA_DOCKER_FLAGS --privileged"
      NIX_CONFIG_LINES="$NIX_CONFIG_LINES
sandbox = true
sandbox-fallback = false
build-users-group = nixbld"
      shift
      ;;
    *) break ;;
  esac
done

if [ -t 0 ]; then
  TTY_FLAG="-it"
fi

# Ensure the pinned image (correct platform) is available; fall back to a cached copy
# when offline. For a pinned immutable tag the pull is a cheap manifest check.
docker pull -q $PLATFORM "$IMAGE" >/dev/null 2>&1 \
  || docker image inspect "$IMAGE" >/dev/null 2>&1 \
  || { echo "nix-shell.sh: cannot obtain $IMAGE (offline, not cached)" >&2; exit 1; }

# Keep the /nix store cache consistent with the image. The image symlinks /etc and /bin/sh
# into /nix/store/...-base-system; a volume seeded by a different image shadows /nix and
# leaves those dangling. Key the volume to the pin string: reuse while the pin is unchanged,
# recreate (Docker re-seeds it from the image on the next mount) when the pin changes.
have="$(docker volume inspect "$STORE_VOL" --format '{{index .Labels "nixImage"}}' 2>/dev/null || true)"
if [ "$have" != "$IMAGE" ]; then
  docker volume rm "$STORE_VOL" >/dev/null 2>&1 || true
  docker volume create --label nixImage="$IMAGE" "$STORE_VOL" >/dev/null
fi

ARGS=""
for arg in "$@"; do
  ARGS="$ARGS '$(echo "$arg" | sed "s/'/'\\\\''/g")'"
done

# Nix runs as root in here, and libgit2 won't open a repository that root doesn't own: claude-01's
# clone is claude's ("repository path '/work' is not owned by current user"). macOS's Docker shows the
# mount as root's, so the Mac never met it. The setting lives in the container's own layer (--rm).
docker run --rm $TTY_FLAG $PLATFORM $EXTRA_DOCKER_FLAGS $SSH_FLAGS \
  -v "$REPO_ROOT:/work" \
  -v "$STORE_VOL:/nix" \
  -w /work/nix \
  -e NIX_CONFIG="$NIX_CONFIG_LINES" \
  "$IMAGE" \
  sh -c "git config --global --add safe.directory /work && nix $ARGS"
