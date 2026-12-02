| English | 한국어 |
|---|---|
| [English README](README.md) | [한국어 README](README-ko.md) |

# BBAI64 TIDL 포팅 기록

BeagleBone AI-64(J721E)에서 Debian 13.8을 기반으로 TI ONNX Runtime의 TIDL Execution Provider로 추론을 실행한 기록과 재현 자료입니다.

**확인된 성과:** ResNet18 전체 49개 노드 TIDL 배정, 실제 추론 및 CPU 출력 비교 통과, 워밍업 1회와 반복 10회 성공, 반복 출력 변화 0. MMA 직접 사용 근거·제품 정확도·장시간 안정성은 별도 검증 항목입니다.

## 먼저 읽을 문서

| 문서 | 내용 |
|---|---|
| [작업 재현 핵심 노트](summary/01-reproduction-ko.md) | 새 Debian 13.8 SD에서 설치부터 추론까지 재현하는 절차 |
| [시행착오 확인용 노트](summary/02-troubleshooting-ko.md) | 단계별 문제와 해결, 상세 자료 링크 |
| [TIDL 포팅 정보 노트](summary/03-porting-checklist-ko.md) | 다른 버전·보드에서 확인할 호환성 및 검증 기준 |

새 SD 카드에 Debian 13.8 이미지를 플래시한 뒤 가이드의 전체 절차가 통과했습니다. 재현에는 대용량 로컬 산출물을 포함한 [summary/files](summary/files) 전체가 필요합니다. 시작 전에 `payload/SHA256SUMS`를 확인하세요.

## 검증 구성

| 항목 | 버전·설정 |
|---|---|
| 보드 | BeagleBone AI-64 / TI J721E |
| OS | Debian 13.8 (arm64, 새 SD에서 전체 재현 검증 완료) |
| 커널 | 6.18.39-arm64-k3-r47 기반, 호환 패치 적용 tidl3 |
| PSDK | RTOS 11.02.00.06 / 대응 Linux 11.02.00.04 |
| TIDL Tools / TI ONNX Runtime | 11_02_04_00 / 1.15.0 |
| Python TIDL | CPython 3.12.12 / NumPy 1.26.4 / `sudo python3.12` |
| MCU2_0 펌웨어 | ETHFW 비활성화 |
| ORT 실행 | 단일 스레드·순차 실행·spin 비활성화 |

## 현재 보드 상태

2026-12-01 읽기 전용 조회에서 Debian 13.8 (arm64), 커널 `6.18.39-arm64-k3-r47-tidl3`, 부팅 항목 `tidl-vxe-test`와 DTB `/ti/bbai64-tidl-vxe.dtb`를 확인했다. C71x는 `j7-c71_0-fw`로 running 상태다.

APT 패키지 목록 갱신은 활성 상태다. `apt-daily.timer`는 enabled/active이며 `APT::Periodic::Update-Package-Lists=1`이다. 자동 업그레이드는 `apt-daily-upgrade.timer` disabled/inactive와 `APT::Periodic::Unattended-Upgrade=0`을 확인했다. [상세 구성과 확인 명령](summary/01-reproduction-ko.md)

### APT 자동 업그레이드 비활성화 권장사항

검증된 보드 환경을 유지하려면 패키지 목록 갱신은 허용하고 설치된 패키지의 자동 업그레이드를 끈다. 보드에서 아래 명령을 실행한다.

```bash
printf '%s\n' 'APT::Periodic::Update-Package-Lists "1";' \
  'APT::Periodic::Unattended-Upgrade "0";' |
  sudo tee /etc/apt/apt.conf.d/99-bbai64-periodic >/dev/null
sudo systemctl disable --now apt-daily-upgrade.timer
apt-config dump | grep 'APT::Periodic'
systemctl is-enabled apt-daily-upgrade.timer
```

확인 결과에서 `Unattended-Upgrade`는 `0`, `apt-daily-upgrade.timer`는 `disabled`여야 한다. 수동 `apt upgrade`는 계속 실행할 수 있다. 자동 업그레이드를 다시 켜거나 수동으로 패키지를 갱신하면 TI 런타임 호환성이 달라질 수 있으므로, 버전 변경 후 Native/C++와 Python 추론을 다시 검증한다.

## 카메라와 VXE 확장

D435i RGB 입력, VXE 합성 H.264 인코딩, D435i에서 SSH를 거쳐 호스트 GStreamer로 재생하는 경로를 실기에서 확인했습니다. 현재 스트리밍 재현 기준은 **1280×720·30 fps, VXE 목표 500 kbit/s**입니다. VXE 부팅에서 TIDL 추론 회귀와 합성 H.264 인코딩 중 C++ 추론을 확인했습니다. 실제 카메라 스트리밍과 TIDL 추론의 동시 실행, JPEG 대비 CPU·전송량·수신 성능은 후속 검증 항목입니다.

- [스트리밍 재현 명령](camera-display/vxe-port/streaming-ko.md)
- [카메라·디스플레이 작업 과정](camera-display/worklog-ko.md) 및 [성과와 후속 계획](camera-display/outcomes-ko.md)

## 상세 근거

- [포팅 가능성·양자화 재평가 및 반복 검증 결과](bbai64-porting/docs/porting-reassessment-ko.md)
- [IPC·RPMsg·TIDL 실행 장애 분석](bbai64-porting/docs/rpmsg-failure-analysis-ko.md)
- [ETHFW의 역할과 비활성화 영향](bbai64-porting/docs/ethfw-role-and-disable-ko.md)
- [초기 SDK·Device Tree 사전 분석](docs/psdk-porting-preanalysis-ko.md)

상세 문서는 조사 당시의 상태와 중간 절차를 포함합니다. 재현은 최신 핵심 노트를 우선하고, 과거 실패 단계를 그대로 반복하지 마세요.

## 작업 원칙

SDK 원본은 읽기 전용으로 유지합니다. 커널 빌드와 배포, 보드 업로드·설치·재부팅은 사용자가 수행합니다. 정상 부트 환경과 SD 복구 수단을 보존한 상태에서 단계별로 적용합니다.

이 저장소는 README, summary 전체 및 summary에서 참조하는 Markdown 문서를 중심으로 관리합니다. 제외된 바이너리·로그 링크는 원래 작업 공간이 있어야 열릴 수 있습니다.

## 개발 노트

이 프로젝트는 AI 코딩 도구의 도움을 받아 개발되었습니다. 포팅 절차, 커널 수정 사항 및 검증 결과는 프로젝트의 개발·시험 기록을 바탕으로 문서화했습니다.

이 저장소는 독립적인 실험 프로젝트이며, Texas Instruments 또는 BeagleBoard.org의 공식 지원을 받지 않습니다.
