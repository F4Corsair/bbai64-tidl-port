# Debian 13.8에서 Python TIDL 포팅 검증

[English](debian13.8-validation-en.md)

Debian 13.8에서 검증된 TIDL Python 런타임의 사용법과 실기 결과다. SDK 및 ABI 근거와 검증 묶음의 변경은 [사전 조사](preanalysis-ko.md)와 [후보 패치](debian13.8-validation.patch)에 기록했다.

## 보드의 고정 Python 경로

2026-12-02에 검증된 묶음을 `/home/debian/.local/opt/tidl-python/3.12.12`에 배치했다. 새 로그인에서 기존 `~/.profile`이 추가하는 `~/.local/bin/python3.12`가 SDK 런타임을 실행한다. 실행기는 프로세스에만 TI 라이브러리 경로와 기본 `SOC=J721E`를 설정한다. 새 로그인에서 3.12.12, NumPy 1.26.4, TI ORT 1.15.0, TIDL EP 등록을 확인했다. 시스템 `python3`와 `python3.13`은 3.13.5다. 일반 계정은 런타임 import까지 확인했다. 되돌리려면 사용자 홈의 실행기와 해당 버전 디렉터리만 제거한다.

관리자 실행용으로 `/usr/local/bin/python3.12`와 root 소유 런타임 `/usr/local/lib/tidl-python-3.12.12`도 배치했다. `sudo python3.12 -V`에서 3.12.12를 확인했다. TI 라이브러리는 체크섬이 일치하는 별도 복사본을 사용한다. 되돌리려면 위 두 관리자 설치 경로를 제거한다.

## 공식 YOLO7 예제

보드에서 기존 모델, 컴파일 아티팩트, 입력 이미지가 준비된 예제 디렉터리에서 실행한다. 기존 `outputs/yolo7/offload` 결과를 비교에 쓸 경우 실행 전에 별도 보관한다.

```bash
cd ~/tidl/runtimes/examples/python/basic_example
python3 -V
python3.12 -V
sudo python3.12 -V
sudo python3.12 ./basic_example.py --infer --models yolo7 --verbose
```

일반 계정 실행은 TI EP 로딩과 338개 노드의 TIDL 배정까지 진행했으나 Vision Apps 초기화에서 `/dev/mem`과 전용 DMA heap에 접근하지 못해 `Create state function failed`로 종료됐다. 현재 `/dev/mem`은 `root:kmem 0640`, DMA heap은 `root:root 0600`이다. 관리자 권한 비교에서 DMA heap·IPC 초기화가 통과했고, 동일 모델로 종료 코드 0, 338/338 노드 오프로딩, 20프레임 처리, `outputs/yolo7/offload` 저장을 확인했다. 예제가 보고한 평균 전체 시간은 40.64 ms, 서브그래프 시간은 38.47 ms였다. 이 측정은 해당 실행에 한정된다. 이후 위 PATH 명령의 성공은 사용자 실기 결과로 확인했다. [일반 계정 로그](board-results.BXW9Wd/yolo7.log) · [장치 권한](board-results.BXW9Wd/access.log) · [관리자 비교 로그](board-results.BXW9Wd/yolo7-sudo.log)

장치 권한과 sudo 설정은 변경하지 않았다. Python과 VXE 인코딩의 동시 실행, 일반 계정 가속 추론, 순정 이미지부터의 Debian 13.8 전체 재현은 후속 검증 항목이다.

## Debian 13.8 Python 실기 결과

`tidl-kernel-test-3`에서 일반 계정 import로 CPython 3.12.12, NumPy 1.26.4, TI ORT 1.15.0 및 TIDL EP 등록을 확인했다. 이어 위임받은 sudo로 Native/C++ 전후 회귀 및 격리 Python 검증을 수행했다. Native 초기화·종료는 전후 통과했고 C++는 각각 워밍업 1회와 측정 10회를 완료했다. 최대 절대오차는 모두 0.722227, 반복 편차는 0이었다.

A·B·C·공식 Wrapper는 각각 11회 추론을 완료했다. 케이스별 graph 표식 11회와 증가하는 TIDL benchmark 타임스탬프를 확인했다. 반복 편차와 A 대비 최대 절대차는 모두 0이며 원시 출력 파일 4개의 해시가 일치했다. 매핑에는 격리된 pybind, staging의 TI provider·TIDL RT·Vision Apps, diagnostic-lib의 RPMsg 0.6.11이 기록됐다. 시스템 Python 출력 및 모델 체크섬 검사 결과도 전후 동일했다.

회수본은 `board-results.800dz8/results.tar`이고 SHA256은 `a1233bf2a32127b0da3357b0fa67471670c65dbf4778109c8bc36b98198b50a8`다. 두 C++ 진단 묶음의 내부 체크섬을 확인했다. VXE 부팅에서도 같은 네 케이스와 전후 Native/C++ 회귀를 통과했다. [VXE 비교](vxe-ab-ko.md)

## 첫 실기 결과

Debian 13.8의 `tidl-vxe-test` 부팅에서 Native 초기화는 통과했다. C++는 단일 스레드 설정으로 TIDL 세션 생성, 49/49 노드 위임, TIDL 그래프 검증 및 CPU 추론까지 완료했다. 첫 `target.Run()` 직전 로그가 마지막 단계였고 EP Invoke 표식 없이 120초 제한으로 종료됐다. C71x 상태와 RPMsg 장치 목록은 전후가 같고 C71x trace는 양쪽 모두 비어 있었다. Python 단계는 실행되지 않았다. 회수한 진단 파일 45개의 SHA256은 보드 경로를 로컬 추출 경로로 바꿔 대조한 결과 모두 일치했다.

Debian 13.8의 tidl-kernel-test-3에서 Native 초기화 성공을 사용자 실행 결과로 확인했다. 회수한 bbai64-tidl-control.SkmBbI.tar의 진단 파일 45개 체크섬이 일치했다. C++는 종료 0, 워밍업 1회와 측정 10회, 최대 절대오차 0.722227, 반복 편차 0, 평균 5.82137 ms를 기록했다. C71x는 전후 모두 running이었다. 이번 Python 검증은 이 부팅에서 진행한다. [VXE 비교](vxe-ab-ko.md)

## 호스트에서 후보 확인 및 전송

호스트에서 아래 명령으로 후보를 확인하고 보드의 새 임시 디렉터리로 전송한다. 보드 실행은 사용자가 담당하며 기존 진단용 sudo 권한이 필요하다. 동일 세션에서 스트리밍 등 다른 DSP 워크로드는 실행하지 않는다.

```bash
cd /home/corsair/Documents/sdk/ti_sdk_lab/bbai64-porting/python-ort-validation
printf '%s  %s\n' 34d03312cd53ebdf9632924e47afa09b17692aeadbe1c18e79086efae8a34c6b python-ort-debian13.8.tar.gz |
    sha256sum -c -
remote=$(ssh beagle 'mktemp -d /tmp/bbai64-python13.8.XXXXXX')
scp python-ort-debian13.8.tar.gz "beagle:$remote/"
ssh -t beagle "cd '$remote' && exec bash --noprofile --norc"
```

## 보드에서 검증

열린 보드 셸에서 실행한다. 최초 Native/C++ 기준선 실패 시 Python으로 넘어가지 않는다. Python 실패 시에도 실행 전후 비교를 위해 회귀 시험을 한 번 수행한다. C71x 상태가 바뀌었다는 로그가 나오면 즉시 중단하고 결과를 회수한다.

```bash
set -e -o pipefail
work=$PWD
port=$HOME/bbai64-porting
model=$HOME/models/resnet18
printf '%s  %s\n' 34d03312cd53ebdf9632924e47afa09b17692aeadbe1c18e79086efae8a34c6b python-ort-debian13.8.tar.gz |
    sha256sum -c -
test "$(cat /etc/debian_version)" = 13.8
test "$(uname -r)" = 6.18.39-arm64-k3-r47-tidl3
grep -w 'bbai64_tidl.entry=tidl-kernel-test-3' /proc/cmdline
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
python3 -VV | tee "$work/system-python-before.log"
(cd "$model" && sha256sum -c SHA256SUMS) | tee "$work/model-before.log"
mkdir "$work/before" "$work/after"
for phase in before after; do
    (
        cd "$work/$phase"
        sudo env RPMSG_LIB_DIR="$port/rpmsg-work/diagnostic-lib" \
            bash "$port/scripts/04-check-tidl-runtime.sh" --init | tee native.log
        sudo env RPMSG_LIB_DIR="$port/rpmsg-work/diagnostic-lib" \
            bash "$port/scripts/08-check-tidl-repeat.sh" \
            "$model/model.onnx" "$model/artifacts/" "$model/input.f32" 1.0 | tee cpp.log
    )
    if [[ $phase == before ]]; then
        mkdir "$work/runtime"
        tar -xzf "$work/python-ort-debian13.8.tar.gz" -C "$work/runtime"
        python_rc=0
        bash "$work/runtime/run.sh" "$model" "$port" || python_rc=$?
        printf '%s\n' "$python_rc" > "$work/python-runner-exit.txt"
        if (( python_rc == 3 )); then exit 3; fi
    fi
done
python3 -VV | tee "$work/system-python-after.log"
diff -u "$work/system-python-before.log" "$work/system-python-after.log"
(cd "$model" && sha256sum -c SHA256SUMS) | tee "$work/model-after.log"
exit
```

## 통과 조건

- Native는 DSO 로딩과 Vision Apps 초기화·종료 통과를 요구한다. C++는 전후 모두 종료 0, 워밍업 1회와 반복 10회, CPU 대비 최대 절대오차 ≤ 1.0, 반복 편차 0, 매회 양의 TIDL 처리 구간을 확인한다.
- Python은 CPython 3.12.12, NumPy 1.26.4, TI ORT 1.15.0과 TIDL EP 등록을 요구한다. `cases.tsv`에서 A, B 및 공식 Wrapper의 종료 0과 마지막 단계 `pass`를 확인한다. C는 참고 결과다. 실행기 종료 코드만으로 Wrapper 성공을 판단할 수 없다.
- 각 성공 케이스에서 EP 호출과 graph 로그, 11회 출력 비교, 반복 편차 0, 매회 증가하는 benchmark 타임스탬프 및 `comparison.log`의 A 대비 차이 0을 확인한다.
- `loaded_libraries` 기록에서 pybind는 격리 런타임, TIDL EP·TIDL RT·Vision Apps는 staging, RPMsg는 diagnostic-lib에서 로드됐는지 확인한다. shared provider가 로드됐다면 staging 또는 격리 런타임 복사본이어야 한다. Debian ORT 1.21이나 외부 ORT Core가 보이면 원인을 확인한다.

## 호스트에서 결과 회수

실패해도 새 디렉터리의 로그를 회수한다. 회수 후 전용 디렉터리는 사용자가 정리한다. 이번 절차는 현재 부팅의 Python 포팅 검증이며, 프로젝트 전체의 Debian 13.8 재현 및 문서 기준 전환은 별도 단계다.

보드에서 사용자 권한으로 아래 묶음을 만든다. `sudo tar`가 root 소유 진단 로그를 읽고, 셸 리다이렉션이 일반 계정 소유 아카이브에 기록한다.

```bash
work=/tmp/bbai64-python13.8.REPLACE
archive=$(mktemp /tmp/bbai64-python13.8-results.XXXXXX.tar)
sudo tar -C "$work" --exclude='./python-ort-debian13.8.tar.gz' \
    --exclude='./runtime/usr' --exclude='./runtime/results.*/*/artifacts' \
    -cf - . > "$archive" && printf '%s\n' "$archive"
```

호스트에서 `remote_archive`를 위 명령이 출력한 경로로 바꾼다.

```bash
remote_archive=/tmp/bbai64-python13.8-results.REPLACE.tar
local_run=$(mktemp -d "$PWD/board-results.XXXXXX")
scp "beagle:$remote_archive" "$local_run/results.tar"
tar -tf "$local_run/results.tar"
printf '%s\n' "$local_run/results.tar"
```
