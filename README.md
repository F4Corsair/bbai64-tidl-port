| English | 한국어 |
|---|---|
| [English README](README.md) | [한국어 README](README-ko.md) |

# BBAI64 TIDL Porting Record

Implementation notes and reproduction resources for running inference through the TI ONNX Runtime TIDL Execution Provider on BeagleBone AI-64 (J721E) with Debian 13.8.

**Verified results:** all 49 ResNet18 nodes assigned to TIDL; inference and CPU-output comparison passed; one warm-up and ten measured runs completed with no change in repeated outputs. Direct evidence of MMA use, application-level accuracy, and long-duration stability remain separate validation tasks.

## Start here

| Document | Contents |
|---|---|
| [Reproduction essentials](summary/01-reproduction-en.md) | Installation and inference reproduction from a freshly flashed Debian 13.8 SD card |
| [Troubleshooting record](summary/02-troubleshooting-en.md) | Problems encountered, fixes, and links to supporting documents |
| [TIDL porting checklist](summary/03-porting-checklist-en.md) | Component and feature choices, porting order, driver backports, and additional checks |

The complete guide passed on a freshly flashed Debian 13.8 SD card. Reproduction requires the full [summary/files](summary/files) directory, including the large local artifacts. Verify `payload/SHA256SUMS` before starting.

## Validated configuration

| Item | Version or setting |
|---|---|
| Board | BeagleBone AI-64 / TI J721E |
| OS | Debian 13.8 (arm64, full reproduction passed on a fresh SD) |
| Kernel | Based on 6.18.39-arm64-k3-r47, with compatibility patches; tidl3 build |
| PSDK | RTOS 11.02.00.06 / corresponding Linux 11.02.00.04 |
| TIDL Tools / TI ONNX Runtime | 11_02_04_00 / 1.15.0 |
| Python TIDL | CPython 3.12.12 / NumPy 1.26.4 / `sudo python3.12` |
| MCU2_0 firmware | ETHFW disabled |
| ORT execution | Single-threaded, sequential execution, spinning disabled |

## Current board state

A read-only check on 2026-12-01 found Debian 13.8 (arm64), kernel `6.18.39-arm64-k3-r47-tidl3`, boot entry `tidl-vxe-test`, and DTB `/ti/bbai64-tidl-vxe.dtb`. C71x was running with `j7-c71_0-fw`.

APT package-list refresh remains enabled. `apt-daily.timer` is enabled and active, and `APT::Periodic::Update-Package-Lists=1`. Automatic upgrades are disabled. `apt-daily-upgrade.timer` is disabled and inactive, and `APT::Periodic::Unattended-Upgrade=0`. [Configuration and verification commands](summary/01-reproduction-en.md)

### Disable automatic APT upgrades

To preserve the validated board environment, keep package-list refresh enabled and disable automatic upgrades of installed packages. Run these commands on the board.

```bash
printf '%s\n' 'APT::Periodic::Update-Package-Lists "1";' \
  'APT::Periodic::Unattended-Upgrade "0";' |
  sudo tee /etc/apt/apt.conf.d/99-bbai64-periodic >/dev/null
sudo systemctl disable --now apt-daily-upgrade.timer
apt-config dump | grep 'APT::Periodic'
systemctl is-enabled apt-daily-upgrade.timer
```

Verify that `Unattended-Upgrade` is `0` and that `apt-daily-upgrade.timer` is disabled. Manual `apt upgrade` remains available. Re-enabling automatic upgrades or updating packages manually can affect TI runtime compatibility. Rerun Native/C++ and Python inference checks after package versions change.

## Camera and VXE extension

Board tests confirmed D435i RGB input, synthetic VXE H.264 encoding and D435i playback on the host through SSH and GStreamer. The current streaming baseline is **1280×720 at 30 fps with a VXE target bitrate of 500 kbit/s**. The VXE boot passed TIDL regression checks, including C++ inference during synthetic H.264 encoding. Concurrent camera streaming and TIDL inference, and CPU, traffic and receiver comparisons with JPEG, remain open.

- [Streaming reproduction commands](camera-display/vxe-port/streaming-en.md)
- [Camera and display work log](camera-display/worklog-en.md) and [outcomes and follow-up](camera-display/outcomes-en.md)

## Supporting evidence

- [Porting feasibility, quantization reassessment, and repeated-run results](bbai64-porting/docs/porting-reassessment-en.md)
- [IPC, RPMsg, and TIDL execution failure analysis](bbai64-porting/docs/rpmsg-failure-analysis-en.md)
- [ETHFW responsibilities and the impact of disabling it](bbai64-porting/docs/ethfw-role-and-disable-en.md)
- [Initial SDK and Device Tree analysis](docs/psdk-porting-preanalysis-en.md)

Detailed documents include historical states and intermediate procedures. Use the latest reproduction essentials when reproducing the setup; do not repeat superseded failure stages.

## Working rules

Keep the original SDK read-only. The user builds and deploys kernels and performs board uploads, installation, and reboots. Apply changes incrementally while preserving a working boot configuration and an SD-card recovery path.

This repository primarily tracks the README files, all of summary, and Markdown documents referenced from summary. Links to excluded binaries and logs may require the original workspace.

## Development Note

This project was developed with assistance from AI coding tools. Porting procedures, kernel modifications, and validation results are documented based on the project's development and testing records.

This repository is an independent experimental project and is not officially supported by Texas Instruments or BeagleBoard.org.
