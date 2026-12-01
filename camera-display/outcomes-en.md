# BBAI64 camera and display outcomes

[한국어](outcomes-ko.md) · [Plan and work log](worklog-en.md)

**D435i-to-VXE H.264 playback over SSH succeeded on the host.** The result is based on the user’s board test. TIDL regression and quantitative streaming measurements remain open.

| Work item | Outcome and remaining validation |
|---|---|
| D435i RGB | Confirmed USB 5 Gbit/s and 1920×1080 YUYV at 30 fps. The log contained 300 full-size buffers and one short error buffer. [Capture analysis](d435i-rgb/preflight-en.md) |
| Software JPEG streaming | The user reported scaling and JPEG encoding at 30 fps and successful TCP/SSH ProxyJump transport. Remote playback interruptions remain. [Work log](worklog-en.md) |
| VXE H.264 | The candidate boot registered `/dev/video1`. Synthetic NV12 produced 300 decodable 1280×720 H.264 frames. The collected kernel log showed no VXE timeout or DMA error. [Board result and kernel warnings](vxe-port/results-en.md) |
| VXE remote streaming | Initial 640×360 playback over SSH succeeded. The current reproduction baseline is 1280×720 at 30 fps with a VXE target bitrate of 500 kbit/s. Quantitative performance remains to be measured. [Reproduction commands](vxe-port/streaming-en.md) |
| IMX219 and VPAC ISP | CSI modules and SDK RAW/DCC fixtures are available. The live CSI receivers were disabled and the SK overlay failed to merge. A BBAI64 overlay, CSI ownership, sensor capture and VISS execution remain to be validated. [Board assessment](board-assessment/report-en.md) |
| MiniDP | Confirmed Linux `DP-1` registration and the built-in MHDP firmware setting. Link, EDID, physical output and DSS ownership remain open. [Board assessment](board-assessment/report-en.md) |

## Next steps

1. **TIDL regression.** In the same `tidl-vxe-test` boot, run the existing model and inputs to check output agreement and repeatability. Test with streaming off first. If it passes, repeat with streaming on and record inference latency, failures and VXE errors.
2. **JPEG versus H.264.** Use the same scene, lighting, 1280×720 at 30 fps, SSH route and 60-second measurement window. Run JPEG quality 75 and VXE at a target 500 kbit/s three times each. Record board GStreamer and SSH CPU, tunneled bytes, received frame count and longest playback gap. Compare measured receive FPS and the difference between sender and receiver frame counts. Use the same on-screen timer for end-to-end latency if needed.
3. **Operating settings.** Check whether H.264 lowers CPU and traffic without increasing playback gaps. If needed, vary bitrate and GOP one at a time and compare picture quality and recovery time. Validate the selected settings with a 30-minute stream alongside TIDL. Resume IMX219 and MiniDP work when their hardware and ownership can be tested.

The two top-level reports are entry points for a future project `docs/` index. Detailed procedures, evidence and source live in the work folders. Generated VXE binaries, the external source checkout and raw board results remain local.
