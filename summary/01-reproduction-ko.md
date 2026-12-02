# 순정 Debian 13.8 BBAI64에서 TIDL 환경 재현

새 SD에 Debian 13.8 이미지를 플래시한 뒤 A–H의 전체 절차를 실기에서 통과했다. 이 문서는 Debian 13.8을 재현 기준으로 사용한다.

## 시작 조건

재현 입력은 완전한 `summary/files` 디렉터리다. `payload/`에는 검증된 커널·모듈, SDK 런타임과 펌웨어, ResNet18 및 YOLO7, VXE 산출물과 Python 묶음이 있다. 큰 바이너리는 로컬 재현 자료이므로 Git 체크아웃만으로는 준비되지 않는다. 작업 호스트로 디렉터리 전체를 복사하고 `payload/SHA256SUMS`를 통과해야 시작한다.

- 보드는 BeagleBone AI-64 / J721E GP, BeagleBoard Trixie Xfce 2026-07-24 계열의 별도 시험 SD다. Debian 13.8과 별도 시험 SD에서 부팅할 수 있어야 한다. 순정 SD의 Debian 버전이 다르면 먼저 사용자가 시험 SD를 13.8로 준비한 뒤 진행한다.
- 설치할 커널 릴리스는 전송된 커널 묶음에서 결정한다. SDK Linux 11.02.00.04와 RTOS 11.02.00.06에 대응하는 TI ORT 1.15.0 및 Tools 11_02_04_00을 사용한다.
- 실패 즉시 중단하는 명령 블록은 괄호까지 함께 실행한다. 오류가 나면 해당 블록에서 멈추며 로그인 셸은 유지된다. 명령은 호스트와 보드 위치를 구분해 실행한다. 부트 파일 설치·편집·복원과 재부팅은 사용자가 직접 수행한다.
## A. 호스트에서 묶음 확인 및 전송

프로젝트 루트에서 실행한다. 출력된 전송 묶음의 SHA256을 기록한다.

```bash
(
set -e
(cd summary/files/payload && sha256sum -c SHA256SUMS)
bundle=$(mktemp /tmp/bbai64-repro.XXXXXX.tar.gz)
tar -czf "$bundle" -C summary/files scripts src staging rpmsg-work payload
sha256sum "$bundle"
ssh beagle 'test ! -e ~/bbai64-repro.tar.gz'
scp "$bundle" beagle:bbai64-repro.tar.gz
)
```

## B. 보드에서 입력 준비

출력된 외부 SHA256이 A와 같은지 확인하고 계속한다. 패키지 설치 후에도 Debian 13.8을 확인한다.

```bash
(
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
dpkg-query -W base-files libc6 libstdc++6
apt-config dump | grep 'APT::Periodic'
)
```

현재 보드와 같은 업데이트 정책을 적용하려면 사용자가 `/etc/apt/apt.conf.d/99-bbai64-periodic`에 아래 두 값을 설정한다. 이후 `sudo systemctl disable --now apt-daily-upgrade.timer`를 실행한다. `apt-config dump`의 유효 값과 두 타이머의 상태를 확인한다.

```text
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "0";
```

## C. 사용자 부트 파일과 모듈 설치

실제 SD 부트 파티션이 `/boot/firmware`에 마운트돼 있는지 확인한다. 현재 순정 커널 버전은 기록용이다. 설치할 릴리스는 묶음 안의 모듈 디렉터리에서 읽고, 이미지와 모듈이 같은 릴리스인지 확인한다. 이전 시도로 설치 대상이 이미 있으면 출력된 경로를 확인한다.

```bash
(
set -euo pipefail
cd "$HOME/bbai64-porting"
export PATH="/usr/sbin:/sbin:$PATH"
if ! command -v modinfo >/dev/null; then
  printf 'modinfo is missing. Install kmod and rerun step C: sudo apt-get install kmod\n' >&2
  exit 1
fi
shopt -s nullglob
packages=(payload/*-local-package.tar.gz)
if (( ${#packages[@]} != 1 )); then
  printf 'Expected one kernel archive in payload/, found %s\n' "${#packages[@]}" >&2
  exit 1
fi
stage=$(mktemp -d "$PWD/.kernel-package.XXXXXX")
trap 'rm -rf -- "$stage"' EXIT
tar --no-same-owner -xzf "${packages[0]}" -C "$stage"
(cd "$stage" && sha256sum -c SHA256SUMS)
modules=("$stage"/lib/modules/*/)
if (( ${#modules[@]} != 1 )); then
  printf 'Expected one release directory in the kernel archive\n' >&2
  exit 1
fi
k=$(basename "${modules[0]}")
printf 'Currently running: %s\nPackage release: %s\n' "$(uname -r)" "$k"
boot=/boot/firmware
conf=$boot/extlinux/extlinux.conf
mountpoint -q "$boot" || { printf 'Boot partition is not mounted: %s\n' "$boot" >&2; exit 1; }
test -r "$conf"
for path in "/lib/modules/$k" "$boot/Image-$k.gz" \
    "/boot/config-$k" "/boot/System.map-$k" \
    "$boot/ti/k3-j721e-bbai64-tidl-candidate.dtb" "$boot/ti/bbai64-tidl-vxe.dtb"; do
  if [[ -e $path || -L $path ]]; then
    printf 'Installation target already exists: %s\n' "$path" >&2
    exit 1
  fi
done
rpmsg=("$stage/lib/modules/$k/kernel/drivers/rpmsg/rpmsg_char.ko"*)
if (( ${#rpmsg[@]} != 1 )); then
  printf 'Expected one rpmsg_char module for %s\n' "$k" >&2
  exit 1
fi
for module in "${rpmsg[0]}" payload/vxe-enc.ko; do
  vermagic=$(modinfo -F vermagic "$module")
  if [[ ${vermagic%% *} != "$k" ]]; then
    printf 'Module release mismatch: %s (%s, expected %s)\n' "$module" "$vermagic" "$k" >&2
    exit 1
  fi
done
for file in "$stage/boot/config-$k" "$stage/boot/System.map-$k" "$stage/boot/Image-$k.gz"; do
  if [[ ! -f $file ]]; then
    printf 'Required kernel file missing: %s\n' "$file" >&2
    exit 1
  fi
done
sudo cp -a "$stage/lib/modules/$k" /lib/modules/
sudo install -m644 "$stage/boot/config-$k" "$stage/boot/System.map-$k" /boot/
sudo install -m644 "$stage/boot/Image-$k.gz" "$boot/"
sudo install -m644 staging/dt/k3-j721e-bbai64-tidl-candidate.dtb payload/bbai64-tidl-vxe.dtb "$boot/ti/"
sudo install -Dm644 payload/vxe-enc.ko "/lib/modules/$k/updates/vxe-enc.ko"
sudo depmod -a "$k"
cmp "$stage/boot/Image-$k.gz" "$boot/Image-$k.gz"
cmp staging/dt/k3-j721e-bbai64-tidl-candidate.dtb "$boot/ti/k3-j721e-bbai64-tidl-candidate.dtb"
cmp payload/bbai64-tidl-vxe.dtb "$boot/ti/bbai64-tidl-vxe.dtb"
printf 'Use this kernel entry in extlinux.conf: /Image-%s.gz\n' "$k"
)
```

## D. 펌웨어와 부트 항목

검증된 noeth MCU2_0을 포함한 펌웨어 다섯 개를 설치한다. 아래 설치 블록을 실행하기 전에 필요한 원본을 사용자가 직접 보관한다.

**변경 전 보관할 대상**

- `/boot/firmware/extlinux/extlinux.conf`의 원본 내용.
- `/lib/firmware/`의 기존 `j7-c66_0-fw`, `j7-c66_1-fw`, `j7-c71_0-fw`, `j7-main-r5f0_0-fw`, `j7-main-r5f0_1-fw`. 심볼릭 링크는 원래 대상 경로를, 일반 파일은 파일 자체를 보관한다. 원래 없던 이름은 기록해 둔다.

```bash
(
set -euo pipefail
cd "$HOME/bbai64-porting"
firmware=/lib/firmware
dest=$firmware/bbai64-psdk-11.02
if [[ -L $dest || ( -e $dest && ! -d $dest ) ]]; then
  printf 'Unexpected firmware directory: %s\n' "$dest" >&2
  exit 1
fi
sudo mkdir -p -- "$dest"
while read -r name image; do
  source="staging/firmware/vision_apps_evm/$image"
  installed="$dest/$image"
  alias="$firmware/$name"
  target="bbai64-psdk-11.02/$image"

  if [[ -e $installed || -L $installed ]]; then
    if [[ -L $installed ]] || ! cmp -s -- "$source" "$installed"; then
      printf 'Existing firmware differs: %s\n' "$installed" >&2
      exit 1
    fi
  else
    sudo install -m644 -- "$source" "$installed"
  fi

  if [[ -L $alias && $(readlink -- "$alias") == "$target" ]]; then
    cmp -- "$source" "$alias"
    continue
  fi
  if [[ -d $alias && ! -L $alias ]]; then
    printf 'Firmware alias path is a directory: %s\n' "$alias" >&2
    exit 1
  fi
  sudo ln -sfnT -- "$target" "$alias"
  cmp -- "$source" "$alias"
done < staging/manifests/firmware-map.tsv
)
```

위 설치 블록은 같은 내용으로 재실행할 수 있다. 파일과 링크가 이미 일치하면 유지한다. 설치 성공 후 사용자가 `extlinux.conf`를 직접 편집한다. SD의 FAT 부트 파티션이 일반 계정에 쓰기 가능하면 일반 편집기를 사용한다. 파일이 쓰기 가능하지 않으면 사용자가 `sudo vi /boot/firmware/extlinux/extlinux.conf`로 직접 편집한다.

```bash
vi /boot/firmware/extlinux/extlinux.conf
```

기존 부트 항목을 보존하고 아래 두 항목을 직접 추가한다. `append`는 정상 SD 항목의 값을 복사한 뒤 표식을 추가한다. 재현 기준 root는 `/dev/mmcblk1p3`이고 새 항목에는 `fdtdir` 및 `initrd`가 없다. 첫 검증은 `tidl-kernel-test-3`를 선택하고 마지막에는 `tidl-vxe-test`를 기본으로 지정한다.

아래 예시는 순정 `microSD (default)` 항목을 기준으로 한다. 현재 정상 항목의 `append` 값이 예시와 다르면 보드의 값을 사용한다. 두 `kernel` 줄의 `/Image-<package-release>.gz`를 C 단계에서 출력한 실제 경로로 바꾼다.

```text
label tidl-kernel-test-3
    kernel /Image-<package-release>.gz
    append console=ttyS2,115200n8 earlycon=ns16550a,mmio32,0x02800000 root=/dev/mmcblk1p3 ro rootfstype=ext4 fsck.repair=yes resume=/dev/mmcblk1p2 rootwait net.ifnames=0 bbai64_tidl.entry=tidl-kernel-test-3
    fdt /ti/k3-j721e-bbai64-tidl-candidate.dtb

label tidl-vxe-test
    kernel /Image-<package-release>.gz
    append console=ttyS2,115200n8 earlycon=ns16550a,mmio32,0x02800000 root=/dev/mmcblk1p3 ro rootfstype=ext4 fsck.repair=yes resume=/dev/mmcblk1p2 rootwait net.ifnames=0 bbai64_tidl.entry=tidl-vxe-test
    fdt /ti/bbai64-tidl-vxe.dtb
```

```bash
grep -E '^[[:space:]]*(default|label|kernel|fdt|append)[[:space:]]' /boot/firmware/extlinux/extlinux.conf
```

출력에서 기존 항목, 새 두 항목과 기본값을 확인한 뒤 사용자가 동기화하고 재부팅한다. 복구할 때는 원래 SD 항목으로 부팅하거나 다른 PC에서 SD를 열어 `extlinux.conf`의 원본을 복원한다. 위 다섯 펌웨어 이름에는 보관한 링크 또는 파일을 복원하고, 원래 없던 이름은 새 링크만 제거한다. 원본이 없는 새 시험 SD는 시작 이미지로 다시 플래시할 수 있다.

## E. 기본 TIDL 부팅 검증

```bash
(
set -e
cd "$HOME/bbai64-porting"
bash scripts/01-check-boot-dt.sh --entry tidl-kernel-test-3
bash scripts/02-check-remoteproc.sh
sudo bash scripts/03-check-ipc-dma.sh --allocate
sudo env RPMSG_LIB_DIR="$PWD/rpmsg-work/diagnostic-lib" bash scripts/04-check-tidl-runtime.sh --init
sudo env RPMSG_LIB_DIR="$PWD/rpmsg-work/diagnostic-lib" bash scripts/08-check-tidl-repeat.sh \
  "$HOME/models/resnet18/model.onnx" "$HOME/models/resnet18/artifacts/" \
  "$HOME/models/resnet18/input.f32" 1.0
)
```

04 성공, 08의 종료 0, 워밍업 1회·측정 10회, 매회 benchmark 및 CPU 대비 최대 절대오차 ≤ 1.0, 반복 편차 0을 확인한다.

## F. VXE 부팅 검증

사용자가 `tidl-vxe-test`로 부팅한다. 아래 검사 후 VXE 장치 등록과 C++ 반복 추론의 E 기준을 확인한다.

```bash
(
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
)
```

보드에서 송신한다. `/dev/video5`는 시험 당시 D435i 컬러 노드다. 번호가 다르면 1080p30 YUYV 컬러 노드를 선택한다. GStreamer의 `h264parse`, `mpegtsmux`와 `tcpserversink`가 필요하다.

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

호스트 터미널 1에서 SSH 터널을 연다.

```bash
ssh -N -L 5000:127.0.0.1:5000 beagle

```

호스트 터미널 2에서 영상을 수신한다. `tsdemux`와 `avdec_h264` 플러그인이 필요하다. 영상이 표시되면 송수신 경로가 동작한 것이다.

```bash
gst-launch-1.0 -v \
  tcpclientsrc host=127.0.0.1 port=5000 ! \
  tsdemux latency=0 ! h264parse ! avdec_h264 ! \
  videoconvert ! autovideosink sync=false

```

## G. 공유 Python 3.12 설치

root 소유 런타임을 `/opt/tidl-python/3.12.12`에 한 번만 배치한다. 일반 및 sudo PATH의 `/usr/local/bin/python3.12`가 동일 런타임을 실행한다. 순정 로그인에서 사용자별 동명 실행기가 없어야 한다.

```bash
(
set -e
cd "$HOME/bbai64-porting"
sudo bash scripts/install-tidl-python.sh "$PWD/payload/python-ort-debian13.8.tar.gz" "$PWD"
test "$(command -v python3.12)" = /usr/local/bin/python3.12
python3.12 -V
sudo python3.12 -V
python3 -V
python3.13 -V
python3.12 -c 'import sys,numpy,onnxruntime as o; print(sys.executable,numpy.__version__,o.__version__,o.get_available_providers())'
)
```

일반·sudo 모두 Python 3.12.12, 시스템 `python3`은 3.13.5를 확인한다. import 결과는 NumPy 1.26.4, TI ORT 1.15.0과 TIDL EP를 포함해야 한다. 복구 시 사용자 또는 위임받은 관리자가 위 실행기와 버전 디렉터리만 제거한다.

## H. 공식 YOLO7과 최종 회귀 검증

스트리밍을 중지하고 실행한다. 장치 접근을 위해 기존 sudo 권한을 사용한다. 예제는 묶음의 모델, TIDL 아티팩트와 입력 이미지를 읽고 새 `outputs/yolo7/offload`에 저장한다.

```bash
(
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
)
```

YOLO7 종료 0, 338/338 노드 오프로딩, 20개 프레임 디렉터리와 양의 TIDL 서브그래프 시간을 확인한다. 마지막 Native/C++도 E의 기준을 충족해야 한다. 단계별 로그, 입력 매니페스트, 부트 항목 및 패키지 버전을 보존한다.
