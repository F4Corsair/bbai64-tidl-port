# Troubleshooting Record and Supporting Documents

For the working configuration, follow the [reproduction essentials](01-reproduction-en.md). Use this record if a previously encountered failure returns; these are not steps to reproduce.

| Stage | Observation → required change | Details |
|---|---|---|
| Debian 13.6 → 13.8 | On 2026-11-25, automatic APT maintenance updated `base-files` from `13.8+deb13u6` to `13.8+deb13u8` and also updated `libc6`. The board’s APT history recorded `/usr/bin/unattended-upgrade`. | [Current settings and checks](01-reproduction-en.md) |
| Release identification | Initial 11.02.00.07 assumption → confirmed RTOS .06/Linux .04/Tools 11_02_04_00 | [Initial analysis](../docs/psdk-porting-preanalysis-en.md), [reassessment](../bbai64-porting/docs/porting-reassessment-en.md) |
| DT/cores | Stock BBAI64 carveouts did not match SDK ELF addresses → integrate the SDK map into the board DT | [Strategy](../docs/bbai64-porting-strategy-en.md), [candidate map](files/staging/dt/sdk-memory-map.dtsi) |
| DMA heap | Vision Apps heap absent → kernel patch 0001 | [Backport rationale](../bbai64-porting/patches/ti-dma-backport-en.md) |
| DMA address | Missing ioctl/mapping failure → 0002+0003, using the K3 parent DMA device | [Earlier build guide](../bbai64-porting/patches/tidl2-build-start-en.md) |
| RTOS initialization | MCU2_0 running without endpoint 13; progress stopped inside ETHFW → noeth | [ETHFW responsibilities and limitations](../bbai64-porting/docs/ethfw-role-and-disable-en.md) |
| Diagnostic visibility | Truncated trace → R5F cache writeback | [Diagnostic variant](../bbai64-porting/firmware-work/deployment-trace-wb-en.md) |
| RPMsg address | Library returned0 for src=-1; TIDL session stalled → expose the actual address with kernel0004 | [tidl3 patch](files/patches/0004-rpmsg-char-report-bound-local-endpoint-address.patch), [full analysis](../bbai64-porting/docs/rpmsg-failure-analysis-en.md) |
| Model compilation | SIGBUS immediately after Docker tivxInit → shm_size=1gb | [Analysis](../tidl/sigbus-analysis-en.md), [Docker configuration](../tidl/compose.yaml) |
| Historical C++ TIDL Run | ORT Run stalled after graph verification. The C++ probe recovered with intra-op and inter-op set to 1, sequential execution, and spinning disabled in both sessions. | [Threading diagnosis](../bbai64-porting/docs/ort-thread-diagnostics-en.md) |
| Repeated execution | One warm-up+10 runs passed; output drift 0 → preserve working settings | [Repeat guide](../bbai64-porting/docs/repeat-validation-en.md), [reassessment](../bbai64-porting/docs/porting-reassessment-en.md) |
| D435i remote video | JPEG encoded at 30 fps but SSH playback stalled → switched to VXE H.264 and MPEG-TS, with playback confirmed. The cause and improvement remain unmeasured | [Work log](../camera-display/worklog-en.md), [current commands](../camera-display/vxe-port/streaming-en.md) |
| VXE encoder | No encoder node on r47 → added the r47 external module and VXE DT node. All 300 synthetic H.264 frames decoded | [Assessment](../camera-display/vxe-port/preanalysis-en.md), [board results](../camera-display/vxe-port/results-en.md) |
| First C++ call on the VXE boot | First `target.Run()` timed out at 120 seconds. Later idle C++, concurrent synthetic encoding and C++, and idle Python passed. Cause remains unresolved | [Comparison](../bbai64-porting/python-ort-validation/vxe-ab-en.md) |
| YOLO7 `Create state function failed` | Ordinary user could not open `/dev/mem` or the TIDL DMA heap. `sudo python3.12` passed with 338/338 nodes and 20 frames | [Python guide and logs](../bbai64-porting/python-ort-validation/debian13.8-validation-en.md) |
| IMX219 | SK DTBO merge failed with `FDT_ERR_NOTFOUND` → verify the BBAI64 CSI path and Linux/RTOS ownership | [Board assessment](../camera-display/board-assessment/report-en.md) |

`running`, `Initialization Done`, and RPMsg device presence do not prove inference success. The original 04 could incorrectly pass because SDK code overwrote an error status; the current script also checks error logs. The original 05 used Unverified/exit 2 for a functional pass with incomplete MMA evidence. The current version reports functional success separately from remaining validation.

The Python follow-up passed with the official TI TIDL Tools `11_02_04_00` wrapper and TI ORT 1.15.0 on the ported BBAI64. The direct Python sessions also passed with only intra-op set to 1 and with all thread settings left at their defaults. All four cases completed 11/11 TIDL inferences with identical outputs for the tested ResNet18 input. The historical C++ stall cause, the exact ETHFW function that stopped, and direct MMA counters remain unverified. [Python results](../bbai64-porting/python-ort-validation/results-en.md)

Do not attribute the current inference behavior to historical DSS/Sciclient errors emitted at boot without further evidence.
