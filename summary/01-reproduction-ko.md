# 순정 BBAI64 → TIDL 환경 재현

## 시작 조건

재현 입력은 완전한 `summary/files` 디렉터리다. `payload/`에는 검증된 커널·모듈, SDK 런타임과 펌웨어, ResNet18 및 YOLO7, VXE 산출물과 Python 묶음이 있다. 큰 바이너리는 로컬 재현 자료이므로 Git 체크아웃만으로는 준비되지 않는다. 작업 호스트로 디렉터리 전체를 복사하고 `payload/SHA256SUMS`를 통과해야 시작한다.

- 보드는 BeagleBone AI-64 / J721E GP, BeagleBoard Trixie Xfce 2026-07-24 계열의 별도 시험 SD다. Debian 13.8과 기존 순정 부트 DT가 준비돼 있어야 한다. 순정 SD의 Debian 버전이 다르면 먼저 사용자가 시험 SD를 13.8로 준비한 뒤 진행한다.
- 대상 커널은 `6.18.39-arm64-k3-r47-tidl3`다. SDK Linux 11.02.00.04와 RTOS 11.02.00.06에 대응하는 TI ORT 1.15.0 및 Tools 11_02_04_00을 사용한다.
- 오류가 나면 해당 단계에서 중단한다. 명령은 호스트와 보드 위치를 구분해 실행한다. 부트 파일 설치·편집·복원과 재부팅은 사용자가 직접 수행한다.
## A. 호스트에서 묶음 확인 및 전송

프로젝트 루트에서 실행한다. 출력된 전송 묶음의 SHA256을 기록한다.

```bash
set -e
(cd summary/files/payload && sha256sum -c SHA256SUMS)
bundle=$(mktemp /tmp/bbai64-repro.XXXXXX.tar.gz)
tar -czf "$bundle" -C summary/files scripts src staging rpmsg-work payload
sha256sum "$bundle"
ssh beagle 'test ! -e ~/bbai64-repro.tar.gz'
scp "$bundle" beagle:bbai64-repro.tar.gz
```

## B. 보드에서 입력 준비

출력된 외부 SHA256이 A와 같은지 확인하고 계속한다. 패키지 설치 후에도 Debian 13.8을 확인한다.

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

현재 보드와 같은 업데이트 정책을 적용하려면 사용자가 `/etc/apt/apt.conf.d/99-bbai64-periodic`에 아래 두 값을 설정한다. 이후 `sudo systemctl disable --now apt-daily-upgrade.timer`를 실행한다. `apt-config dump`의 유효 값과 두 타이머의 상태를 확인한다.

```text
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "0";
```

## C. 사용자 부트 파일과 모듈 설치

실제 SD 부트 파티션이 `/boot/firmware`에 마운트돼 있는지 확인한다.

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

## D. 펌웨어와 부트 항목

검증된 noeth MCU2_0을 포함한 펌웨어 다섯 개를 설치한다. 기존 링크는 복구 디렉터리에 보관한다.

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

기존 부트 항목을 보존하고 아래 두 항목을 직접 추가한다. `append`는 정상 SD 항목의 값을 복사한 뒤 표식을 추가한다. 재현 기준 root는 `/dev/mmcblk1p3`이고 새 항목에는 `fdtdir` 및 `initrd`가 없다. 첫 검증은 `tidl-kernel-test-3`를 선택하고 마지막에는 `tidl-vxe-test`를 기본으로 지정한다.

| label | kernel | fdt | append marker |
|---|---|---|---|
| `tidl-kernel-test-3` | `/Image-6.18.39-arm64-k3-r47-tidl3.gz` | `/ti/k3-j721e-bbai64-tidl-candidate.dtb` | `bbai64_tidl.entry=tidl-kernel-test-3` |
| `tidl-vxe-test` | `/Image-6.18.39-arm64-k3-r47-tidl3.gz` | `/ti/bbai64-tidl-vxe.dtb` | `bbai64_tidl.entry=tidl-vxe-test` |

```bash
diff -u /boot/firmware/extlinux/extlinux.conf.pre-bbai64-repro /boot/firmware/extlinux/extlinux.conf
```

차이가 위 항목과 의도한 기본값뿐이면 사용자가 동기화하고 재부팅한다. 필요 시 원래 SD 항목을 선택하고 백업 extlinux와 펌웨어 링크를 직접 복원한다.

## E. 기본 TIDL 부팅 검증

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

04 성공, 08의 종료 0, 워밍업 1회·측정 10회, 매회 benchmark 및 CPU 대비 최대 절대오차 ≤ 1.0, 반복 편차 0을 확인한다.

## F. VXE 부팅 검증

사용자가 `tidl-vxe-test`로 부팅한다. 아래 검사 후 VXE 장치 등록과 C++ 반복 추론의 E 기준을 확인한다.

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

일반·sudo 모두 Python 3.12.12, 시스템 `python3`은 3.13.5를 확인한다. import 결과는 NumPy 1.26.4, TI ORT 1.15.0과 TIDL EP를 포함해야 한다. 복구 시 사용자 또는 위임받은 관리자가 위 실행기와 버전 디렉터리만 제거한다.

## H. 공식 YOLO7과 최종 회귀 검증

스트리밍을 중지하고 실행한다. 장치 접근을 위해 기존 sudo 권한을 사용한다. 예제는 묶음의 모델, TIDL 아티팩트와 입력 이미지를 읽고 새 `outputs/yolo7/offload`에 저장한다.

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

YOLO7 종료 0, 338/338 노드 오프로딩, 20개 프레임 디렉터리와 양의 TIDL 서브그래프 시간을 확인한다. 마지막 Native/C++도 E의 기준을 충족해야 한다. 단계별 로그, 입력 매니페스트, 부트 항목 및 패키지 버전을 보존한다. 이 문서의 순정 SD 전체 실기 검증은 별도로 수행한다.
