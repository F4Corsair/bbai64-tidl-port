# TIDL regression comparison across VXE boots

[한국어](vxe-ab-ko.md)

## Hardware comparison results

On Debian 13.8 with `tidl-vxe-test`, the `vxe_enc` module was loaded and the encoder was bound to `img_enc`. Native initialization and repeated C++ inference passed with the encoder idle and during VXE H.264 encoding of synthetic 720p30 input. Both C++ trials completed one warm-up and ten measured runs with a maximum absolute CPU error of 0.722227 and zero drift. Mean inference time was 5.59948 ms idle and 6.39191 ms during encoding.

The concurrent run used a 500 kbit/s target. The encoded file grew from 66,310 to 604,825 bytes during the C++ check. Host decoding completed without error across 314 H.264 frames. Both diagnostic manifests passed, and C71x state matched before and after. The original timeout did not recur under these conditions. Camera input, network streaming, long-duration concurrency remain untested in this concurrent trial.

The collected archive is `board-results.MV11dK/results.tar` with SHA256 `3d5e70e281a3d5b502f44a204ed519481eb202e2921ae53f62ebb4b3a8376532`.

### Python inference with VXE idle

On Debian 13.8 with the VXE driver bound and streaming idle, CPython 3.12.12, NumPy 1.26.4 and TI ORT 1.15.0 passed validation. A, B, C and the official wrapper each passed 11 calls with advancing TIDL timestamps. Maximum absolute error was 0.7222270966, drift was zero, and the output SHA256 matched the control boot. Native/C++ checks passed before and after Python. [Collected logs](board-results.08tu7L/results.tar)

Collect the existing successful run on the board. Copy the printed path with `scp beagle:<printed-path> .` on the host. Check `REPEAT_OK`, one warm-up, ten measured calls, error ≤ 1.0, and zero drift.

```bash
archive=$(mktemp /tmp/bbai64-tidl-control.XXXXXX.tar)
sudo tar -C /tmp/bbai64-tidl-ab.hMosYQ/tidl-results -cf - run-diag.9cd1pF > "$archive" &&
    printf '%s\n' "$archive"
```

After Python validation, select the existing `tidl-vxe-test` entry. Run this block before starting streaming. The default is VXE idle. Each run creates a new output directory.

```bash
(
set -e -o pipefail
phase=vxe-idle
case "$phase" in
    control) entry=tidl-kernel-test-3 ;;
    vxe-idle|bound-idle|encoding) entry=tidl-vxe-test ;;
    *) exit 2 ;;
esac
test "$(cat /etc/debian_version)" = 13.8
test "$(uname -r)" = 6.18.39-arm64-k3-r47-tidl3
grep -w "bbai64_tidl.entry=$entry" /proc/cmdline
port=$HOME/bbai64-porting
model=$HOME/models/resnet18
work=$(mktemp -d "/tmp/bbai64-tidl-$phase.XXXXXX")
printf 'RESULTS=%s\n' "$work"
cd "$work"
{
    uname -a
    cat /etc/debian_version /proc/cmdline
    dpkg-query -W base-files libc6 libstdc++6
    sha256sum /boot/firmware/Image-6.18.39-arm64-k3-r47-tidl3.gz \
        /boot/firmware/ti/{k3-j721e-bbai64-tidl-candidate,bbai64-tidl-vxe}.dtb \
        /lib/firmware/j7-c71_0-fw "$port"/staging/lib/*.so* \
        "$port/rpmsg-work/diagnostic-lib/libti_rpmsg_char.so.0"
    sha256sum "$model/model.onnx" "$model/input.f32"
    (cd "$model/artifacts" && find . -type f -print0 | sort -z | xargs -0 sha256sum)
} > "$work/environment.log"
device=/sys/bus/platform/devices/4200000.video-encoder
{
    printf 'phase=%s\n' "$phase"
    if [[ -d /sys/module/vxe_enc ]]; then echo module=loaded; else echo module=absent; fi
    if [[ -L $device/driver ]]; then readlink "$device/driver"; else echo driver=unbound; fi
    ps -eo pid,comm | grep -E 'gst-launch|ffmpeg' || true
} | tee vxe-state.log
sudo env RPMSG_LIB_DIR="$port/rpmsg-work/diagnostic-lib" \
    bash "$port/scripts/04-check-tidl-runtime.sh" --init | tee native.log
sudo env RPMSG_LIB_DIR="$port/rpmsg-work/diagnostic-lib" \
    bash "$port/scripts/08-check-tidl-repeat.sh" \
    "$model/model.onnx" "$model/artifacts/" "$model/input.f32" 1.0 | tee cpp.log
)
```

1. If the idle run reproduces the first-inference timeout, collect logs and repeat once on `tidl-kernel-test-3` with `phase=control`. A second control pass establishes a boot-associated regression. If failure occurred without binding, investigate DT and boot initialization first.
2. If the unbound run passes, load the module using the existing deployment guide and repeat with `phase=bound-idle`. An already-bound initial run counts as the bound idle sample.
3. After a bound idle pass, use the existing streaming guide, confirm playback and repeat with `phase=encoding`. Collect results at the first failure before moving to another condition. If all conditions pass, record the initial timeout as not reproduced.

[VXE deployment](../../camera-display/vxe-port/deployment-en.md) · [Streaming](../../camera-display/vxe-port/streaming-en.md)

Set `work` below to the printed `RESULTS` path for each run. Copy the printed archive to the host with SCP.

```bash
work=/tmp/bbai64-tidl-REPLACE
archive=$(mktemp /tmp/bbai64-tidl-comparison.XXXXXX.tar)
sudo tar -C "$work" -cf - . > "$archive" && printf '%s\n' "$archive"
```
