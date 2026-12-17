#!/bin/sh
# Stands in for zfs and zpool (test.yml installs it under both names). It answers what community.general.zfs and the role ask,
# and appends every command that would change something to $STUB_ZFS/changes, with whether the mountpoint was there already.
# STUB_ZFS/mountpoint says where a new dataset lands, as inheriting from its pool would. STUB_ZFS/mounted is its `mounted`.
case "$(basename "$0") $1" in
  "zpool get") printf 'NAME  PROPERTY  VALUE    SOURCE\npool  version   -        default\n' ;;
  "zfs list") test -e "$STUB_ZFS/exists" ;;
  "zfs create")
    dir=$(cat "$STUB_ZFS/mountpoint")
    test -e "$dir" && was=there || was=absent
    echo "$* (mountpoint was $was)" >> "$STUB_ZFS/changes"
    mkdir -p "$dir" && touch "$STUB_ZFS/exists" ;;
  "zfs get")
    case "$*" in
      *property,source*) printf 'type\t-\nmountpoint\tinherited from pool\n' ;;
      *mountpoint,mounted*) cat "$STUB_ZFS/mountpoint" "$STUB_ZFS/mounted" ;;
      *) echo "stub-zfs: unexpected: $*" >&2; exit 64 ;;
    esac ;;
  *) echo "$(basename "$0") $*" >> "$STUB_ZFS/changes"; exit 64 ;;
esac
