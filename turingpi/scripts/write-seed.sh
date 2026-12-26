#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo "Usage: $(basename "$0") <src.img.xz> <out.img.xz> <fat-label> <user-data> <meta-data>"
    echo
    echo "Decompress <src.img.xz>, check that its first partition is the FAT filesystem labelled"
    echo "<fat-label>, replace the cloud-init seed there (user-data and meta-data), read both back, and"
    echo "compress the result to <out.img.xz>, with the <out.img.xz>.sha turingpi/scripts/flash-node.sh"
    echo "needs. HOST_USERNAME in user-data becomes the username of the item in 1Password's Home Lab vault"
    echo "that has the name of the host in meta-data. Needs xz, mtools and op."
    exit 1
}

[[ $# -eq 5 ]] || usage
SRC="$1" OUT="$2" LABEL="$3" USER_DATA="$4" META_DATA="$5"
[[ "$OUT" == *.img.xz && "$LABEL" =~ ^[A-Za-z0-9_-]+$ ]] || usage
for f in "$SRC" "$USER_DATA" "$META_DATA"; do
    [[ -f "$f" ]] || { echo "Error: no $f"; exit 1; }
done
for tool in xz mcopy mtype mlabel shasum op; do
    command -v "$tool" >/dev/null || { echo "Error: $tool not found in PATH (mtools: brew install mtools)"; exit 1; }
done

# The username isn't in the repo. A temporary copy of user-data gets it, and that goes into the image. Before the
# image is decompressed, so that a missing name costs nothing.
HOST="$(sed -n 's/^local-hostname: *//p' "$META_DATA")"
if [[ "$(grep -cx '  - name: HOST_USERNAME' "$USER_DATA")" != 1 || ! "$HOST" =~ ^[a-z0-9-]+$ ]]; then
    echo "Error: $USER_DATA needs one line '  - name: HOST_USERNAME', and $META_DATA a local-hostname"
    exit 1
fi
HOST_USERNAME="$(op read "op://Home Lab/$HOST/username")"
if [[ ! "$HOST_USERNAME" =~ ^[a-z_][a-z0-9_-]*$ ]]; then
    echo "Error: the username field of $HOST in 1Password is empty or isn't a Linux username"
    exit 1
fi
SEED="$(mktemp)"
trap 'rm -f "$SEED"' EXIT
sed "s/^  - name: HOST_USERNAME$/  - name: $HOST_USERNAME/" "$USER_DATA" > "$SEED"

# For an <out.img.xz> of <name>.img.xz, the image is seeded as <name>.img.part and renamed once it is
# written, read back and compressed, so an interrupted run never leaves an image that looks finished.
PART="${OUT%.xz}.part"
mkdir -p "$(dirname "$OUT")"
echo "Decompressing to $PART..."
xz -dc "$SRC" > "$PART"

# le <file> <offset> <bytes>: the little-endian unsigned integer at that byte offset.
le() {
    local -a b
    local hex="" i
    read -r -a b < <(od -An -tx1 -v -j "$2" -N "$3" "$1")
    for ((i = ${#b[@]} - 1; i >= 0; i--)); do hex+="${b[i]}"; done
    echo $((16#$hex))
}

# Partition 1's start sector, with 512-byte sectors. On an MBR disk (Ubuntu's raspi image) it is at
# byte 454. A GPT disk (rk1-armbian-minimal) has one protective MBR entry of type ee and its header
# ("EFI PART") at byte 512: the header's byte 72 gives the sector of the entry array, and the first
# entry's byte 32 its first sector. mtools reads the filesystem in place there (@@<n>S), so no disk
# tool and no mount is involved.
if [[ "$(od -An -tx1 -j 450 -N 1 "$PART" | tr -d ' \n')" == ee &&
      "$(od -An -tx1 -j 512 -N 8 "$PART" | tr -d ' \n')" == 4546492050415254 ]]; then
    LBA="$(le "$PART" $((512 * $(le "$PART" $((512 + 72)) 8) + 32)) 8)"
else
    LBA="$(le "$PART" 454 4)"
fi
FS="$PART@@${LBA}S"
if [[ "$LBA" -eq 0 ]] || ! grep -qi "^ Volume label is $LABEL" <<< "$(mlabel -s -i "$FS" :: 2>&1)"; then
    echo "Error: partition 1 of $PART is not the FAT filesystem labelled $LABEL"
    exit 1
fi

# -D o overwrites the file of the same name. stdin is /dev/null, so a name-clash prompt can't wait
# for input; the read-back below catches a file that wasn't written.
echo "Writing user-data and meta-data into $LABEL..."
mcopy -D o -i "$FS" "$SEED" ::user-data < /dev/null
mcopy -D o -i "$FS" "$META_DATA" ::meta-data < /dev/null
mtype -i "$FS" ::user-data | cmp - "$SEED"
mtype -i "$FS" ::meta-data | cmp - "$META_DATA"

# The BMC decompresses .xz itself, so the stream it receives is a fraction of the image. -T0 makes a
# multi-block file, as the rk1-armbian-minimal releases are. xz deletes <name>.img.part once
# <name>.img.part.xz is complete; -f replaces one left by an interrupted run.
echo "Compressing to $OUT..."
xz -T0 -f "$PART"
mv -f "$PART.xz" "$OUT"
(cd "$(dirname "$OUT")" && shasum -a 256 "${OUT##*/}") > "$OUT.sha"
echo "Seeded image: $OUT"
