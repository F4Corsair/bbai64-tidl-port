# Reproduce the TIDL environment from a stock BBAI64

## Starting conditions

The reproduction input is the complete `summary/files` directory. Its `payload/` contains the verified kernel and modules, SDK runtime and firmware, ResNet18 and YOLO7 assets, VXE artifacts and Python bundle. Large binaries are local reproduction assets. Copy the entire directory to the host and pass `payload/SHA256SUMS` before starting.

- Use a separate test SD on a GP BeagleBone AI-64 / J721E with the BeagleBoard Trixie Xfce 2026-07-24 image family, Debian 13.8 and the stock boot DT. If the stock SD reports another release, prepare the test SD with Debian 13.8 first.
- The kernel is `6.18.39-arm64-k3-r47-tidl3`. The payload matches SDK Linux 11.02.00.04, RTOS 11.02.00.06, TI ORT 1.15.0 and Tools 11_02_04_00.
- Stop at the first error. Run commands at the indicated host or board. The user performs boot-file installation, editing, restoration and reboots.
## A. Verify and transfer the payload on the host

Start at the project root. Record the SHA256 of the transmitted archive.

```bash
set -e
(cd summary/files/payload && sha256sum -c SHA256SUMS)
bundle=$(mktemp /tmp/bbai64-repro.XXXXXX.tar.gz)
tar -czf "$bundle" -C summary/files scripts src staging rpmsg-work payload
sha256sum "$bundle"
ssh beagle 'test ! -e ~/bbai64-repro.tar.gz'
scp "$bundle" beagle:bbai64-repro.tar.gz
```

## B. Prepare inputs on the board

Compare the printed outer checksum with A before extraction. Confirm Debian 13.8 after package installation.

```bash
set -e
test "$(cat /etc/debian_version)" = 13.8
test "$(uname -m)" = aarch64
cd "$HOME"
read -rp "Host archive SHA256: " expected
printf '%s  %s\n' "$expected" bbai64-repro.tar.gz | sha256sum -c -
test ! -e bbai64-porting
test ! -e models/resnet18
test ! -e tidl
mkdir bbai64-porting
tar --no-same-owner -xzf bbai64-repro.tar.gz -C bbai64-porting
cd bbai64-porting
(cd payload && sha256sum -c SHA256SUMS)
tar --no-same-owner -xzf payload/sdk-runtime.tar.gz
mkdir -p "$HOME/models"
tar --no-same-owner -xzf payload/resnet18.tar.gz -C "$HOME/models"
tar --no-same-owner -xzf payload/yolo7.tar.gz -C "$HOME"
(cd "$HOME/models/resnet18" && sha256sum -c SHA256SUMS)
sudo apt-get update
sudo apt-get install --yes build-essential python3 kmod libegl1 libgles2 libgbm1 \
  v4l-utils gstreamer1.0-tools gstreamer1.0-plugins-base \
  gstreamer1.0-plugins-good gstreamer1.0-plugins-bad
test "$(cat /etc/debian_version)" = 13.8
bash scripts/01-check-boot-dt.sh --baseline
dpkg-query -W base-files libc6 libstdc++6
apt-config dump | grep 'APT::Periodic'
```

To match the current board’s update policy, the user sets the following values in `/etc/apt/apt.conf.d/99-bbai64-periodic` and runs `sudo systemctl disable --now apt-daily-upgrade.timer`. Check the effective values with `apt-config dump` and inspect both timers.

```text
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "0";
```

## C. User installation of boot files and modules

Confirm that the actual SD boot partition is mounted at `/boot/firmware`.

```bash
set -e
cd "$HOME/bbai64-porting"
k=6.18.39-arm64-k3-r47-tidl3
boot=/boot/firmware
conf=$boot/extlinux/extlinux.conf
test ! -e "$conf.pre-bbai64-repro"
test ! -e "/lib/modules/$k"
test ! -e "$boot/Image-$k.gz"
test ! -e "/boot/config-$k"
test ! -e "/boot/System.map-$k"
test ! -e "$boot/ti/k3-j721e-bbai64-tidl-candidate.dtb"
test ! -e "$boot/ti/bbai64-tidl-vxe.dtb"
mkdir kernel-package
tar --no-same-owner -xzf "payload/$k-local-package.tar.gz" -C kernel-package
(cd kernel-package && sha256sum -c SHA256SUMS)
test "$(modinfo -F vermagic "kernel-package/lib/modules/$k/kernel/drivers/rpmsg/rpmsg_char.ko.xz" | cut -d' ' -f1)" = "$k"
test "$(modinfo -F vermagic payload/vxe-enc.ko | cut -d' ' -f1)" = "$k"
sudo cp -a "$conf" "$conf.pre-bbai64-repro"
sudo cp -a "kernel-package/lib/modules/$k" /lib/modules/
sudo install -m644 "kernel-package/boot/config-$k" "kernel-package/boot/System.map-$k" /boot/
sudo install -m644 "kernel-package/boot/Image-$k.gz" "$boot/"
sudo install -m644 staging/dt/k3-j721e-bbai64-tidl-candidate.dtb payload/bbai64-tidl-vxe.dtb "$boot/ti/"
sudo install -Dm644 payload/vxe-enc.ko "/lib/modules/$k/updates/vxe-enc.ko"
sudo depmod -a "$k"
cmp "kernel-package/boot/Image-$k.gz" "$boot/Image-$k.gz"
cmp staging/dt/k3-j721e-bbai64-tidl-candidate.dtb "$boot/ti/k3-j721e-bbai64-tidl-candidate.dtb"
cmp payload/bbai64-tidl-vxe.dtb "$boot/ti/bbai64-tidl-vxe.dtb"
```

## D. Firmware and boot entries

Install the five firmware images, including the verified noeth MCU2_0. Preserve existing aliases in the recovery directory.

```bash
set -e
cd "$HOME/bbai64-porting"
sudo mkdir /lib/firmware/bbai64-psdk-11.02 /lib/firmware/bbai64-repro-backup
while read -r name image; do
  sudo install -m644 "staging/firmware/vision_apps_evm/$image" /lib/firmware/bbai64-psdk-11.02/
  if [[ -e /lib/firmware/$name || -L /lib/firmware/$name ]]; then
    sudo mv -- "/lib/firmware/$name" "/lib/firmware/bbai64-repro-backup/$name"
  fi
  sudo ln -s "bbai64-psdk-11.02/$image" "/lib/firmware/$name"
  cmp "staging/firmware/vision_apps_evm/$image" "/lib/firmware/$name"
done < staging/manifests/firmware-map.tsv
sudoedit /boot/firmware/extlinux/extlinux.conf
```

Preserve the existing entries and add both entries manually. Copy `append` from the working SD entry and add the corresponding marker. The tested root is `/dev/mmcblk1p3`. The new entries have no `fdtdir` or `initrd` directive. Select `tidl-kernel-test-3` for the first check and make `tidl-vxe-test` the final default.

| label | kernel | fdt | append marker |
|---|---|---|---|
| `tidl-kernel-test-3` | `/Image-6.18.39-arm64-k3-r47-tidl3.gz` | `/ti/k3-j721e-bbai64-tidl-candidate.dtb` | `bbai64_tidl.entry=tidl-kernel-test-3` |
| `tidl-vxe-test` | `/Image-6.18.39-arm64-k3-r47-tidl3.gz` | `/ti/bbai64-tidl-vxe.dtb` | `bbai64_tidl.entry=tidl-vxe-test` |

```bash
diff -u /boot/firmware/extlinux/extlinux.conf.pre-bbai64-repro /boot/firmware/extlinux/extlinux.conf
```

If the diff contains only the expected entries and default, the user syncs and reboots. To recover, select the original SD entry and manually restore the backed-up extlinux file and firmware aliases.

## E. Verify the base TIDL boot

```bash
set -e
cd "$HOME/bbai64-porting"
test "$(uname -r)" = 6.18.39-arm64-k3-r47-tidl3
bash scripts/01-check-boot-dt.sh --entry tidl-kernel-test-3
bash scripts/02-check-remoteproc.sh
sudo bash scripts/03-check-ipc-dma.sh --allocate
sudo env RPMSG_LIB_DIR="$PWD/rpmsg-work/diagnostic-lib" bash scripts/04-check-tidl-runtime.sh --init
sudo env RPMSG_LIB_DIR="$PWD/rpmsg-work/diagnostic-lib" bash scripts/08-check-tidl-repeat.sh \
  "$HOME/models/resnet18/model.onnx" "$HOME/models/resnet18/artifacts/" \
  "$HOME/models/resnet18/input.f32" 1.0
```

Require a pass for 04, exit 0 for 08, one warm-up and ten measured runs, a valid benchmark interval per call, maximum absolute CPU error ≤ 1.0 and zero drift.

## F. Verify the VXE boot

The user boots `tidl-vxe-test`. Require VXE device registration and the C++ repeat criteria from E.

```bash
set -e
cd "$HOME/bbai64-porting"
bash scripts/01-check-boot-dt.sh --entry tidl-vxe-test
sudo modprobe vxe_enc
readlink /sys/bus/platform/devices/4200000.video-encoder/driver | grep '/img_enc$'
v4l2-ctl --list-devices
gst-inspect-1.0 v4l2h264enc >/dev/null
sudo env RPMSG_LIB_DIR="$PWD/rpmsg-work/diagnostic-lib" bash scripts/08-check-tidl-repeat.sh \
  "$HOME/models/resnet18/model.onnx" "$HOME/models/resnet18/artifacts/" \
  "$HOME/models/resnet18/input.f32" 1.0
```

Start the board sender. `/dev/video5` was the D435i color node in the test. If the number changed, select the 1080p30 YUYV color node. GStreamer needs `h264parse`, `mpegtsmux` and `tcpserversink`.

```bash
gst-launch-1.0 -v \
  v4l2src device=/dev/video5 io-mode=mmap ! \
  'video/x-raw,format=YUY2,width=1920,height=1080,framerate=30/1' ! \
  videoscale ! videoconvert ! \
  'video/x-raw,format=NV12,width=1280,height=720,framerate=30/1' ! \
  v4l2h264enc extra-controls="controls,video_bitrate=500000,video_gop_size=30,h264_i_frame_period=30" ! \
  h264parse config-interval=-1 ! \
  'video/x-h264,stream-format=byte-stream,alignment=au' ! \
  mpegtsmux alignment=7 ! tcpserversink host=127.0.0.1 port=5000

```

Open the SSH tunnel in host terminal 1.

```bash
ssh -N -L 5000:127.0.0.1:5000 beagle

```

Receive the stream in host terminal 2. The receiver needs the `tsdemux` and `avdec_h264` plugins. A visible picture confirms the streaming path.

```bash
gst-launch-1.0 -v \
  tcpclientsrc host=127.0.0.1 port=5000 ! \
  tsdemux latency=0 ! h264parse ! avdec_h264 ! \
  videoconvert ! autovideosink sync=false

```

## G. Install shared Python 3.12

Install one root-owned runtime under `/opt/tidl-python/3.12.12`. The regular and sudo PATH resolve `/usr/local/bin/python3.12` to the same runtime. Use a stock login without a user-specific command of the same name.

```bash
set -e
cd "$HOME/bbai64-porting"
sudo bash scripts/install-tidl-python.sh "$PWD/payload/python-ort-debian13.8.tar.gz" "$PWD"
test "$(command -v python3.12)" = /usr/local/bin/python3.12
python3.12 -V
sudo python3.12 -V
python3 -V
python3.13 -V
python3.12 -c 'import sys,numpy,onnxruntime as o; print(sys.executable,numpy.__version__,o.__version__,o.get_available_providers())'
```

Both ordinary and sudo invocations must report 3.12.12. System `python3` must report 3.13.5. Import must show NumPy 1.26.4, TI ORT 1.15.0 and the TIDL EP. To roll back, the user or delegated administrator removes only the launcher and versioned directory above.

## H. Official YOLO7 and final regression

Stop streaming before running the example. Use the existing sudo privileges for device access. The example reads the bundled model, TIDL artifacts and inputs, then writes a new `outputs/yolo7/offload` directory.

```bash
set -e -o pipefail
cd "$HOME/tidl/runtimes/examples/python/basic_example"
test ! -e outputs/yolo7/offload
log=$(mktemp "$HOME/yolo7-repro.XXXXXX.log")
sudo python3.12 ./basic_example.py --infer --models yolo7 --verbose |& tee "$log"
grep -F 'Offloaded Nodes - 338, Total Nodes - 338' "$log"
grep -F 'across 20 frames' "$log"
for frame in {1..20}; do
  test -d "outputs/yolo7/offload/frame_$frame"
  test -n "$(find "outputs/yolo7/offload/frame_$frame" -maxdepth 1 -type f -size +0c -print -quit)"
done
cd "$HOME/bbai64-porting"
sudo env RPMSG_LIB_DIR="$PWD/rpmsg-work/diagnostic-lib" bash scripts/04-check-tidl-runtime.sh --init
sudo env RPMSG_LIB_DIR="$PWD/rpmsg-work/diagnostic-lib" bash scripts/08-check-tidl-repeat.sh \
  "$HOME/models/resnet18/model.onnx" "$HOME/models/resnet18/artifacts/" \
  "$HOME/models/resnet18/input.f32" 1.0
```

Require YOLO7 exit 0, 338/338 offloaded nodes, 20 frame directories and a positive TIDL subgraph time. The final Native/C++ runs must meet the criteria in E. Retain logs, the payload manifest, boot entry and package versions. Full hardware reproduction from a stock SD remains a separate verification step.
