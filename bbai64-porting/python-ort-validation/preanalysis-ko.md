# BBAI64 TIDL Python Runtime 포팅 사전 조사

이 문서는 당시 검증 환경의 기록이다. Debian 13.8 배치와 YOLO7 결과는 [현재 가이드](debian13.8-validation-ko.md)를 참고한다.

2026-12-01 · [English](preanalysis-en.md)

**권장 경로는 TI J721E ADAS RootFS에서 확보한 CPython 3.12.12, NumPy 1.26.4, TI ORT 1.15.0을 전용 디렉터리에서 실행하는 것이다.** 이전 Debian 13.6 실기에서 이 조합과 TI 공식 Wrapper로 ResNet18 추론을 검증했다. 현재 보드는 Debian 13.8과 VXE용 DT로 부팅 중이므로, 후속 구현의 첫 실기 통과 조건은 현재 부팅에서 기존 C++ 기준선을 다시 확보하는 것이다. 이번에는 일반 계정 SSH 조회와 호스트 정적 분석을 수행했다. 설치·빌드·추론·재부팅은 수행하지 않았다. [기존 Python 검증 결과](results-ko.md) · [C++ 포팅 재평가](../docs/porting-reassessment-ko.md)

## 1. 기존 환경 조사

| 항목 | 현재 읽기 전용 관측 | 기존 검증과 비교 |
|---|---|---|
| OS와 ABI | Debian 13.8, dpkg `arm64`, 커널 `aarch64`, glibc 2.41 (`2.41-12+deb13u5`), libstdc++6 `14.2.0-19`, `GLIBCXX_3.4.33`까지 관측 | 기존 Python 검증의 Debian은 13.6 |
| Python | `/usr/bin/python3` 3.13.5, PATH에 `python3.12` 없음 | 검증 때 SDK 3.12.12를 별도 경로에서 실행 |
| 부팅 | `6.18.39-arm64-k3-r47-tidl3`, `bbai64_tidl.entry=tidl-vxe-test`, extlinux에 같은 기본 항목과 `/ti/bbai64-tidl-vxe.dtb` | 기존 TIDL 후보는 `tidl-kernel-test-3`, `/ti/k3-j721e-bbai64-tidl-candidate.dtb`. 커널 릴리스 문자열은 동일 |
| DSP와 장치 | `64800000.dsp` running, `j7-c71_0-fw` → `/lib/firmware/bbai64-psdk-11.02/vx_app_rtos_linux_c7x_1.out`, 파일 해시는 staging manifest와 일치. DMA heap과 RPMsg 제어 노드는 root 0600 | 과거 검증도 같은 C71x 펌웨어 이름과 진단용 RPMsg 라이브러리를 사용 |
| 시스템 ORT와 그래픽 라이브러리 | ldconfig에서 `/lib/aarch64-linux-gnu/libonnxruntime.so.1.21` 및 공유 provider 확인. Debian 패키지 `1.21.0+dfsg-1`. `libegl1`, `libgles2`, `libgbm1` 설치 확인 | 기존 TI ORT는 별도 staging 경로의 1.15.0 사용 |

TI 라이브러리의 실제 경로는 보드의 `/home/debian/bbai64-porting/staging/lib/` 아래다. `libonnxruntime.so.1.15.0`, `libtidl_onnxrt_EP.so.1.0`, `libvx_tidl_rt.so.1.0`, `libtivision_apps.so.11.2.0`, `libti_rpmsg_char.so.0.6.10`의 해시가 기존 Python 실행 기록 및 로컬 staging과 일치했다. 기존 실행기는 `/home/debian/bbai64-porting/rpmsg-work/diagnostic-lib/libti_rpmsg_char.so.0`을 우선했고 이 파일의 해시도 당시 기록과 같다. `libonnxruntime_providers_shared.so`는 staging과 RootFS Python 패키지에서 바이트가 동일하다. 현재 모델·입력과 아티팩트 디렉터리의 전체 일반 파일 해시가 기존 기록과 일치했다. 현재 추론 프로세스의 로드 경로는 다음 검증에서 수집한다. [기존 환경·입력 해시](board-results.yuaCA2OL/environment.log) · [staging manifest](../staging/manifests/components.tsv) · [VXE 부팅 가이드](../../camera-display/vxe-port/deployment-ko.md)

조회 기록은 `ssh -o BatchMode=yes -o ConnectTimeout=8 beagle`에서 `cat /etc/debian_version`, `uname -a`, `cat /proc/cmdline`, `cat /boot/firmware/extlinux/extlinux.conf`, `dpkg --print-architecture`, `command -v python3 python3.12`, `python3 -VV`, `getconf GNU_LIBC_VERSION`, `dpkg-query -W`, `ldconfig -p`, `strings`와 `sort -V`로 libstdc++ 심볼 조회, `ls -l`과 `sha256sum`으로 장치·라이브러리·펌웨어·모델 확인, remoteproc의 `name/state/firmware` 읽기를 수행했다. 모델 디렉터리의 `artifacts/`에서는 `find . -type f -print0 | sort -z | xargs -0 sha256sum`으로 과거 목록과 대조했다.

## 2. Python 및 TI Runtime 요구사항

- CPython 3.12 ABI가 TI 패키지의 기준이다. SDK 배치와 과거 실기는 3.12.12이며 TI 스크립트의 대상 Wheel 이름에도 `cp312-cp312-linux_aarch64`가 들어 있다. 현재 시스템 Python 3.13.5는 별도 유지한다.
- NumPy 1.26.4는 SDK에 포함되고 TI 스크립트가 지정하는 재현 기준이다. ORT의 `METADATA`는 `numpy>=1.23.0`을 선언한다. NumPy 2.x는 이 조합에서 검증하지 않았다.
- 최소 입증 조합은 CPython과 표준 라이브러리, NumPy, TI 배포판 `onnxruntime-tidl` 1.15.0(모듈명 `onnxruntime`), 기존 TI Native 라이브러리다. 공식 Wrapper는 선택 사항이며 기존 묶음의 커밋 `bb029fb79929e0fc0c2c13d2d40b13237eabbca1`을 재사용한다. 패키지 관리자로 별도 배포할 경우 ORT 메타데이터의 `coloredlogs`, `flatbuffers`, `packaging`, `protobuf`, `sympy`와 전이 의존성도 버전·해시를 고정한다.
- SDK에는 별도 Native Python API인 `tidlruntime` 0.1.0과 TFLite/TVM 패키지도 있다. 기존 ONNX 추론 검증에는 이 패키지와 `onnx`, OpenCV가 필요하지 않았다. 입력은 기존 float32 파일을 그대로 읽는다. [TI 릴리스 README](https://github.com/TexasInstruments/edgeai-tidl-tools/blob/11_02_04_00/README.md) · [TI 스크립트](https://github.com/TexasInstruments/edgeai-tidl-tools/blob/11_02_04_00/scripts/setup/update_target.sh) · [검증 프로브](probe.py)

## 3. 공식 바이너리와 출처

| 후보 | 확보 결과와 SHA256 |
|---|---|
| PSDK Linux 11.02.00.04 J721E ADAS RootFS | TI 다운로드의 `tisdk-adas-image-j721e-evm.tar.xz`와 같은 이름의 파일을 `sdk_original/`에서 확인. 로컬 SHA256 `a20bc91e370a23e7e81f03a9c879282f373382614f183987eebf06a2233d5e4f`. TI 게시 SHA256과 일치. [릴리스](https://www.ti.com/tool/download/PROCESSOR-SDK-LINUX-J721E/11.02.00.04) · [RootFS 다운로드](https://dr-download.ti.com/software-development/software-development-kit-sdk/MD-U6uMjOroyO/11.02.00.04/tisdk-adas-image-j721e-evm.tar.xz) |
| 기존 검증 묶음 | `python-ort-bbai64.tar.gz`는 위 RootFS의 설치된 `usr/lib/python3.12`와 인터프리터를 보존한다. SHA256 `de0b20d124b3a7927ec5e46f749a24d0d777368ff940181877b4c695d3636ef3`이 기존 기록과 일치. [추출 내역](prepare.sh) · [기록된 해시](python-ort-bbai64.tar.gz.sha256) |
| TI 독립 Wheel | 태그의 스크립트에서 `onnxruntime_tidl-1.15.0-cp312-cp312-linux_aarch64.whl` 확인. TI 서버에서 `ARAGO/11_0`, `11_1`, 추정 경로 `11_2`를 각각 GET한 결과 모두 리다이렉트 후 HTTP 404. 파일과 해시 미확보. 해당 태그의 스크립트는 `REL=11_02_04_00`을 지정하면서 검증 함수에서 `11_02_03_00`만 허용한다. [11_1 후보 경로](https://software-dl.ti.com/jacinto7/esd/tidl-tools/11_02_04_00/OSRT_TOOLS/ARM_LINUX/ARAGO/11_1/onnxruntime_tidl-1.15.0-cp312-cp312-linux_aarch64.whl) · [태그 소스](https://github.com/TexasInstruments/edgeai-tidl-tools/blob/11_02_04_00/scripts/setup/update_target.sh) |
| 일반 PyPI ORT 1.15.0 | 예시 ARM64 Wheel은 CPython 3.11용이며 SHA256 `99c34478cf34d64d72ed5fb0642c9e19d1bc1a42be9ffeda31420dc23a4d0af2` (PyPI 게시값). TI TIDL EP는 TI 포크 기능으로 PyPI 배포판을 후보에서 제외한다. [PyPI 릴리스](https://pypi.org/project/onnxruntime/1.15.0/) |

RTOS 11.02.00.06 설치 트리, 로컬 SDK·Downloads·flash_img의 후보 파일명, staging, RootFS 아카이브 목록을 조사했다. 별도 Linux SDK 설치 트리와 독립 TI Wheel은 발견하지 못했다. RootFS에서 확인한 Wheel은 ensurepip용이며 TI ORT는 설치된 `.dist-info`와 모듈 형태로 확보했다. 다른 릴리스의 flash 이미지나 x86 호스트 패키지는 이번 후보로 사용하지 않았다. [TI SDK 구성](https://software-dl.ti.com/jacinto7/esd/processor-sdk-rtos-jacinto7/11_02_00_06/exports/docs/psdk_rtos/docs/user_guide/sdk_components_j721e.html)

## 4. 바이너리 호환성

기존 묶음의 내부 SHA256 목록을 검증하고 원본 RootFS에서도 pybind 해시와 두 `WHEEL` 태그가 동일함을 확인했다. 다음 표는 확보한 RootFS 설치본과 staging에 대한 `readelf -h -d -V` 결과다. 주요 파일은 모두 ELF64 AArch64다. 설치된 ORT와 NumPy의 `WHEEL` 내부 태그는 `cp312-cp312-linux_x86_64`로 실제 ELF와 불일치한다. NumPy 확장 파일명은 `cpython-312-aarch64-linux-gnu`이고 동일 묶음이 과거 보드에서 import됐다. 설치 트리로 사용하며, 독립 Wheel을 받게 되면 이름·내부 태그·ELF·해시를 다시 확인한다.

| 파일 | 최대 필요 심볼 버전 | 동적 의존성과 검색 경로 |
|---|---|---|
| `python3.12`, `libpython3.12.so.1.0` | GLIBC 2.34 / 2.38 | 실행 파일은 libpython·libc, libpython은 libm·libc. RPATH/RUNPATH 없음 |
| `onnxruntime_pybind11_state.so` | GLIBC 2.38, GLIBCXX 3.4.29, CXXABI 1.3.13 | librt, libstdc++, libm, libgcc_s, libc. RUNPATH `$ORIGIN` |
| `libonnxruntime_providers_shared.so` | GLIBC 2.17 | libstdc++, libm, libgcc_s, libc. RUNPATH `$ORIGIN` |
| NumPy `_multiarray_umath` | GLIBC 2.38 | libm, libgcc_s, libc. RPATH/RUNPATH 없음 |
| C++ `libonnxruntime.so.1.15.0` | GLIBC 2.38, GLIBCXX 3.4.29, CXXABI 1.3.11 | pybind와 같은 시스템 SONAME 목록. RUNPATH `$ORIGIN` |
| `libtidl_onnxrt_EP.so.1.0` | GLIBC 2.38, GLIBCXX 3.4.32 | libstdc++, libm, libgcc_s, libc. RPATH/RUNPATH 없음 |
| `libvx_tidl_rt.so.1.0` | GLIBC 2.17, GLIBCXX 3.4.32 | RPMsg, Vision Apps, librt와 C/C++ 공통 라이브러리. RPATH/RUNPATH 없음 |
| `libtivision_apps.so.11.2.0` | GLIBC 2.38, GLIBCXX 3.4.32 | RPMsg, EGL, GLESv2, GBM, pthread, librt와 C/C++ 공통 라이브러리. RPATH/RUNPATH 없음 |
| staging `libti_rpmsg_char.so.0.6.10` | GLIBC 2.33 | libc. RPATH/RUNPATH 없음 |

Python 바인딩은 ORT Core를 자체 포함하는 형태다. Python 패키지에 독립 Core 라이브러리가 없고 pybind의 `DT_NEEDED`에 `libonnxruntime.so`가 없다. pybind의 SHA256은 `360c3fe1b990b17a2b00e96ecc682d046655f1a1678471434b5a59be9040ac9b`다. pybind의 `dlopen/dlsym` 심볼과 `libtidl_onnxrt_EP.so` 문자열은 EP 지연 로딩을 뒷받침한다. SDK의 EP 소스는 `dlopen("libvx_tidl_rt.so", RTLD_LAZY | RTLD_GLOBAL)`과 Native 심볼 조회를 사용한다. Native RT의 `DT_NEEDED`는 Vision Apps와 RPMsg로 이어진다. [SDK의 EP 소스](../../sdk_original/c7x-mma-tidl/arm-tidl/onnxrt_ep/src/onnxrt_ep.cpp)

## 5. 예상 문제와 대응

- 현재 glibc 2.41과 libstdc++의 GLIBCXX 상한은 조사한 요구값보다 높다. 후속 시험에서 실제 로더 경로와 모든 연쇄·지연 의존성, Python 표준 라이브러리의 추가 확장 모듈을 확인한다. `$ORIGIN` RUNPATH는 모든 전이 의존성에 상속되지 않는다. 시스템 ORT 1.21과 이름이 같은 provider 라이브러리가 있어 캡처한 로드 경로로 판단한다.
- 기존 실행기 순서대로 프로세스 한정 `LD_LIBRARY_PATH`에 diagnostic-lib → staging/lib → SDK Python lib를 지정한다. `PYTHONHOME`은 전용 `usr` 루트로, `PYTHONNOUSERSITE=1`은 실행 환경에 지정한다. 상속된 `LD_PRELOAD`, `PYTHONPATH`, `SKIP_TIOVX_INIT`는 비운다. [기존 실행기](run.sh)
- 장치 접근이 필요한 후속 실기는 사용자가 기존 진단 권한으로 수행한다. 권한·DSP 상태·라이브러리 해시·C++ 기준선 중 하나라도 어긋나면 추론을 중단하고 결과를 보존한다.
- 공식 SDK 설치본으로 진행 가능하므로 ORT 소스 빌드 조사는 보류한다. 확보한 바이너리를 사용할 수 없다고 판정될 때만 TI 1.15.0 포크의 SDK 대응 커밋, TIDL EP 빌드 옵션, CPython 3.12/AArch64 sysroot와 NumPy ABI, 재현 가능한 wheel 빌드(`--parallel 32` 또는 해당 빌드 도구의 동등 옵션)를 조사한다.

## 6. 후속 구현과 완료 조건

| 단계 | 실행 위치·완료 조건 |
|---|---|
| 1. 배포 후보 고정 | 호스트의 새 경로에서 기존 묶음 SHA256과 내부 `SHA256SUMS`를 검증한다. RootFS 경로와 패키지·ELF 해시를 기록한다. 기존 묶음이 일치하면 재추출을 생략한다. [기존 준비 절차](README-ko.md) |
| 2. 현재 부팅의 기준선 | 사용자가 보드에서 기존 C++ repeat runner와 기존 Native smoke 경로를 각각 실행한다. 원래 모델·입력·아티팩트 해시, DT·C71x 상태, 라이브러리 경로 및 로그를 기록한다. C++는 종료 0, 워밍업 1회와 반복 10회, 매회 CPU 대비 최대 절대오차 ≤ 1.0, 반복 편차 0과 양의 TIDL subgraph 구간을 확인한다. [C++ 검증 명령](../docs/repeat-validation-ko.md) · [Native 검증](../../tidl/README-ko.md) |
| 3. 격리 배치·import | 사용자가 새 전용 디렉터리에 묶음을 풀고 기존 `run.sh`와 같은 프로세스 환경을 적용한다. 일반 계정에서 절대 경로의 CPython 3.12.12, NumPy 1.26.4, ORT 1.15.0의 모듈 위치와 `get_available_providers()`에 TIDL EP가 있는지 확인한다. 시스템 `python3`는 호출 전후 3.13.5여야 한다. |
| 4. Python 가속 검증 | 기존 `~/models/resnet18/{model.onnx,artifacts/,input.f32}` 사용. 모델 입력명과 정적 형상으로 little-endian float32 입력을 구성한다. CPU 전용 세션과 `TIDLExecutionProvider` 우선 세션을 생성하고 `artifacts_folder`를 지정한다. 초기 provider 선택을 검사하고 런타임 fallback을 끈다. EP 호출 완료, graph/offload 로그와 `get_TI_benchmark_data()`의 `ts:subgraph_*_proc_start/end` 쌍에서 매회 end > start를 확인한다. 이전 호출의 타임스탬프 재사용 여부도 검사한다. |
| 5. 출력·반복·Wrapper | C++와 같은 입력으로 워밍업 1회와 반복 10회를 실행한다. 매회 CPU와 유한한 동일 shape/dtype, 최대 절대오차 ≤ 1.0, 반복 편차 0을 확인한다. 기존 Python 결과는 최대 오차 0.7222270966, 네 케이스 출력 동일. 가능하면 현재 C++ 원시 배열도 별도 보존해 직접 비교한다. A(안정 설정)부터 시작하고 B(intra-op 1), Wrapper, 필요 시 C(기본값)를 별도 프로세스에서 검증한다. 로그에는 모듈 경로, provider 순서, 오차·편차·타임스탬프·종료 코드와 출력 해시를 보존한다. [기존 실행·결과 회수](README-ko.md) |
| 6. 회귀 및 복구 | Python 실행 종료 후 사용자가 동일 부팅에서 Native/C++ 기준선을 새로 실행한다. 같은 통과 조건과 모델·아티팩트·공유 라이브러리 해시를 대조한다. 실패 시 실행 전후 상태와 로그를 호스트에 회수하고 추가 Python 실행을 중단한다. 격리 실행을 중지하고 사용자가 결과 디렉터리를 정리하면 기존 실행 경로로 복귀할 수 있다. |

## 7. 미확인 사항

현재 Debian 13.8/VXE DT 조합에서의 Native·C++·Python 추론, 실행 프로세스의 실제 provider 및 Native 라이브러리 매핑, 독립 Wheel의 유효 경로·내용이 남아 있다. 과거 결과는 단일 ResNet18과 입력에 대한 단기 기능 검증이며 다른 모델·장시간 반복·동시 실행·제품 정확도나 성능은 검증 범위 밖이다.
