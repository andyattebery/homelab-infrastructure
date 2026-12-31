#!/usr/bin/env bash
# The cases, run by run.sh inside the container.
set -uo pipefail

failed=0
ok()  { printf 'ok    %s\n' "$1"; }
bad() { printf 'FAIL  %s\n' "$1"; [ -z "${2:-}" ] || printf '%s\n' "$2" | sed 's/^/        /'; failed=$((failed + 1)); }
# check <name> <what to show when it fails> <command...>
check() { local name="$1" shown="$2"; shift 2; if "$@"; then ok "$name"; else bad "$name" "$shown"; fi; }
has()   { grep -qF -- "$2" <<< "$1"; }
lacks() { ! grep -qF -- "$2" <<< "$1"; }

quadlets=/etc/containers/systemd

# ---- the block on the faulty RAM: the unit's own command, with the kernel's file replaced. Every page of the spot, and no other.
block=$(sed -n 's/^ExecStart=//p' /files/block-faulty-ram.service | sed 's/\$\$/$/g')
pages=$(eval "${block//\/sys\/devices\/system\/memory\/soft_offline_page//dev/stdout}")
check "RAM block: 64 pages" "$pages" test "$(sort -u <<< "$pages" | wc -l)" -eq 64
check "RAM block: from 0x63c640000 to 0x63c67f000" "$pages" test "$(sort -n <<< "$pages" | sed -n '1p;$p' | paste -s)" = "$((0x63c640000))"$'\t'"$((0x63c67f000))"
(eval "${block//\/sys\/devices\/system\/memory\/soft_offline_page//dev/full}") 2> /dev/null; got=$?
check "RAM block: fails if the kernel refuses a page" "exit $got" test "$got" -ne 0
check "RAM block: systemd accepts the unit" "$(systemd-analyze verify /files/block-faulty-ram.service 2>&1)" systemd-analyze verify /files/block-faulty-ram.service

# ---- gpu-mode's switching, with a stand-in for systemctl and a made-up card
export PATH=/test/stubs:$PATH STATE=/state GPU_MODE_SYSFS_DRM=/drm
mkdir -p /drm/card1/device
printf 'DRIVER=amdgpu\nPCI_ID=1002:7550\n' > /drm/card1/device/uevent
echo $((57 * 1048576)) > /drm/card1/device/mem_info_vram_used
echo $((16304 * 1048576)) > /drm/card1/device/mem_info_vram_total
useradd --uid 1000 player 2>/dev/null

llm_dropin=$quadlets/zinc.container.d/50-gpu-mode.conf
comfy_dropin=$quadlets/comfyui.container.d/50-gpu-mode.conf
# fresh <running unit...>: a machine where only these run
fresh() {
  rm -rf /state "$quadlets"/*.container.d; mkdir -p /state/active /state/limit /state/restarting "$quadlets"
  echo multi-user.target > /state/default
  local u; for u in "$@"; do touch "/state/active/$u"; done
}
gpu_mode() { output=$(bash /files/gpu-mode.sh "$@" 2>&1); rc=$?; }
running() { ls /state/active | tr '\n' ' '; }

fresh comfyui.service tdarr-node.service gpu-encoder-sweep-node.service display-manager.service
echo graphical.target > /state/default
mkdir -p "${comfy_dropin%/*}"; touch "$comfy_dropin"
gpu_mode llm
check "llm: exits 0" "$output" test "$rc" -eq 0
check "llm: zinc.service is the only thing left running" "$(running)" test "$(running)" = "zinc.service "
check "llm: ZINC starts at boot" "$(ls -R $quadlets)" grep -qx 'WantedBy=multi-user.target' "$llm_dropin"
check "llm: comfyui no longer does" "$(ls -R $quadlets)" test ! -e "$comfy_dropin"
check "llm: the host boots without the Steam session" "$(cat /state/default)" test "$(cat /state/default)" = multi-user.target
check "llm: reports the mode" "$output" grep -qE '^mode: +llm$' <<< "$output"

fresh comfyui.service; touch /state/limit/zinc.service
gpu_mode llm
check "llm: starts ZINC after its start limit was hit" "$output" test -e /state/active/zinc.service

fresh zinc.service; mkdir -p "${llm_dropin%/*}"; touch "$llm_dropin"
gpu_mode comfy
check "comfy: comfyui.service is the only thing left running" "$(running)" test "$(running)" = "comfyui.service "
check "comfy: ZINC no longer starts at boot" "$(ls -R $quadlets)" test ! -e "$llm_dropin"

fresh; touch /state/restarting/zinc.service
gpu_mode comfy
check "comfy: a ZINC that systemd is about to start again stays off" "$output" test ! -e /state/restarting/zinc.service

fresh comfyui.service
gpu_mode status
check "status: has a line for ZINC" "$output" grep -qE '^ZINC: +inactive +boot=no$' <<< "$output"
check "status: says nothing about Qwen4 when ZINC is off" "$output" lacks "$output" Qwen4

# ---- nothing still names what is gone
for f in /files/gpu-mode.sh /files/sleep-inhibit.sh /files/sleep-inhibitor.d/*; do
  check "$(basename "$f") names no engine that is gone" "$(grep -nEi 'strata|radiance|llama.?bench|onyx' "$f")" \
    test -z "$(grep -Ei 'strata|radiance|llama.?bench|onyx' "$f")"
done

[ "$failed" -eq 0 ]
