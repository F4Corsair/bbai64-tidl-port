# VXE 부팅의 TIDL 회귀 비교

[English](vxe-ab-en.md)

## 실기 비교 결과

Debian 13.8의 `tidl-vxe-test`에서 `vxe_enc` 모듈이 로드되고 인코더가 `img_enc`에 바인딩된 상태를 확인했다. 유휴 상태와 720p30 합성 입력 VXE H.264 인코딩 중에 Native 초기화와 C++ 반복 추론이 모두 통과했다. 두 C++ 시험에서 각각 워밍업 1회, 측정 10회, CPU 대비 최대 절대오차 0.722227, 반복 편차 0을 확인했다. 평균 추론 시간은 유휴 5.59948 ms, 동시 인코딩 6.39191 ms였다.

동시 시험은 500 kbit/s 목표 설정을 사용했다. C++ 실행 중 인코딩 파일이 66,310바이트에서 604,825바이트로 늘었고 호스트에서 H.264 314프레임을 오류 없이 디코딩했다. 두 진단 묶음의 내부 체크섬과 C71x 전후 상태를 대조했다. 최초 시간 초과는 이번 조건에서 재현되지 않았다. 카메라 실제 입력·네트워크 스트리밍·장시간 동시 실행은 이번 동시 실행 시험 범위에 포함되지 않았다.

회수본은 `board-results.MV11dK/results.tar`이며 SHA256은 `3d5e70e281a3d5b502f44a204ed519481eb202e2921ae53f62ebb4b3a8376532`다.

### VXE 유휴 상태의 Python 추론

Debian 13.8의 VXE 드라이버 바인딩 상태에서 스트리밍을 실행하지 않고 CPython 3.12.12, NumPy 1.26.4 및 TI ORT 1.15.0을 검증했다. A·B·C·공식 Wrapper가 각각 11회 통과했고 매회 TIDL 타임스탬프가 증가했다. 최대 절대오차는 0.7222270966, 반복 편차는 0이며 기존 TIDL 부팅의 출력 파일과 SHA256이 일치했다. Native/C++ 전후 회귀도 통과했다. [회수 로그](board-results.08tu7L/results.tar)

보드에서 기존 성공 로그를 회수한다. 출력된 경로를 호스트에서 `scp beagle:<출력경로> .`로 가져온다. 로그의 `REPEAT_OK`와 워밍업 1회, 측정 10회, 오차 ≤ 1.0, 편차 0을 확인한다.

```bash
archive=$(mktemp /tmp/bbai64-tidl-control.XXXXXX.tar)
sudo tar -C /tmp/bbai64-tidl-ab.hMosYQ/tidl-results -cf - run-diag.9cd1pF > "$archive" &&
    printf '%s\n' "$archive"
```

Python 검증을 마친 뒤 사용자가 기존 `tidl-vxe-test`를 선택한다. 스트리밍을 시작하기 전에 아래 블록을 실행한다. 기본값은 VXE 유휴 상태다. 이후 재시험마다 새 결과 경로가 만들어진다.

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

1. 유휴 상태에서 동일한 첫 추론 시간 초과가 나오면 로그를 회수하고 기존 `tidl-kernel-test-3`에서 `phase=control`로 한 번 반복한다. 기존 부팅이 다시 통과하면 VXE 부팅과 연관된 회귀로 기록한다. 미바인딩 상태에서 실패했다면 DT 및 부팅 초기화를 먼저 조사한다.
2. 미바인딩 상태에서 통과했다면 사용자가 기존 배포 가이드대로 모듈을 로드하고 `phase=bound-idle`로 반복한다. 첫 시험에서 이미 바인딩됐다면 그 결과를 바인딩된 유휴 시험으로 사용한다.
3. 바인딩된 유휴 시험이 통과하면 기존 스트리밍 가이드의 송수신을 실행하고 영상 재생을 확인한 상태에서 `phase=encoding`으로 반복한다. 첫 실패 시 다음 조건으로 넘어가기 전에 결과를 회수한다. 모두 통과하면 최초 장애를 미재현으로 기록한다.

[VXE 배포](../../camera-display/vxe-port/deployment-ko.md) · [스트리밍](../../camera-display/vxe-port/streaming-ko.md)

각 실행의 `RESULTS` 경로를 아래 `work`에 입력한다. 호스트에서 출력된 아카이브를 SCP로 회수한다.

```bash
work=/tmp/bbai64-tidl-REPLACE
archive=$(mktemp /tmp/bbai64-tidl-comparison.XXXXXX.tar)
sudo tar -C "$work" -cf - . > "$archive" && printf '%s\n' "$archive"
```
