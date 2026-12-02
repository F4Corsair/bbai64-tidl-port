# BBAI64 TIDL Python Runtime Porting Preanalysis

This document records the environment at the time of the investigation. See the [current guide](debian13.8-validation-en.md) for the Debian 13.8 deployment and YOLO7 results.

2026-12-01 · [한국어](preanalysis-ko.md)

**Reuse CPython 3.12.12, NumPy 1.26.4, and TI ORT 1.15.0 from the TI J721E ADAS RootFS in a private directory.** This combination and TI's official wrapper already ran ResNet18 on Debian 13.6. The board now runs Debian 13.8 with the VXE device tree, so the first on-board implementation gate is to reproduce the existing C++ baseline on the current boot. This investigation used unprivileged read-only SSH and static analysis on the host. It performed no installation, build, inference, or reboot. [Prior Python results](results-en.md) · [C++ porting reassessment](../docs/porting-reassessment-en.md)

## 1. Existing environment

| Item | Current read-only observation | Prior validation |
|---|---|---|
| OS and ABI | Debian 13.8, dpkg `arm64`, kernel `aarch64`, glibc 2.41 (`2.41-12+deb13u5`), libstdc++6 `14.2.0-19` with exports through `GLIBCXX_3.4.33` | Prior Python run recorded Debian 13.6 |
| Python | `/usr/bin/python3` 3.13.5, with no `python3.12` on PATH | SDK CPython 3.12.12 ran from a private directory |
| Boot | `6.18.39-arm64-k3-r47-tidl3`, cmdline marker `bbai64_tidl.entry=tidl-vxe-test`, matching extlinux default with `/ti/bbai64-tidl-vxe.dtb` | Previous TIDL candidate used `tidl-kernel-test-3` and `/ti/k3-j721e-bbai64-tidl-candidate.dtb`. The kernel release string matches. |
| DSP and devices | `64800000.dsp` running, `j7-c71_0-fw` resolves to `/lib/firmware/bbai64-psdk-11.02/vx_app_rtos_linux_c7x_1.out`, whose hash matches the staging manifest. DMA heap and RPMsg controller nodes are root-owned mode 0600 | Prior validation used the same C71x firmware name and the diagnostic RPMsg library |
| System ORT and graphics libraries | ldconfig lists `/lib/aarch64-linux-gnu/libonnxruntime.so.1.21` and its shared provider. Debian package version is `1.21.0+dfsg-1`. `libegl1`, `libgles2`, and `libgbm1` are installed | TI ORT 1.15.0 ran from the separate staging path |

The TI files under `/home/debian/bbai64-porting/staging/lib/` are `libonnxruntime.so.1.15.0`, `libtidl_onnxrt_EP.so.1.0`, `libvx_tidl_rt.so.1.0`, `libtivision_apps.so.11.2.0`, and `libti_rpmsg_char.so.0.6.10`. Their hashes match both the prior Python run and the local staging files. The prior runner put `/home/debian/bbai64-porting/rpmsg-work/diagnostic-lib/libti_rpmsg_char.so.0` first, and its current hash also matches. The staging and RootFS Python copies of `libonnxruntime_providers_shared.so` are identical. The current model, input, and all regular artifact files match the previous hash record. Actual process mappings remain to be captured. [Prior environment and input hashes](board-results.yuaCA2OL/environment.log) · [Staging manifest](../staging/manifests/components.tsv) · [VXE deployment guide](../../camera-display/vxe-port/deployment-en.md)

The query used `ssh -o BatchMode=yes -o ConnectTimeout=8 beagle` with `cat /etc/debian_version`, `uname -a`, `cat /proc/cmdline`, `cat /boot/firmware/extlinux/extlinux.conf`, `dpkg --print-architecture`, `command -v python3 python3.12`, `python3 -VV`, `getconf GNU_LIBC_VERSION`, `dpkg-query -W`, `ldconfig -p`, `strings` and `sort -V` for libstdc++ symbols, `ls -l` and `sha256sum` for devices and files, and reads of remoteproc `name/state/firmware`. In the model’s `artifacts/` directory, `find . -type f -print0 | sort -z | xargs -0 sha256sum` produced the list compared with the prior baseline.

## 2. Python and TI Runtime requirements

- The TI package targets the CPython 3.12 ABI. The SDK bundle used CPython 3.12.12 on the board, and TI's target wheel filename specifies `cp312-cp312-linux_aarch64`. Keep the system Python 3.13.5 separate.
- NumPy 1.26.4 is both the installed SDK version and TI's reproduction pin. The ORT `METADATA` declares `numpy>=1.23.0`. NumPy 2.x remains untested for this combination.
- The demonstrated minimum is CPython and its standard library, NumPy, TI's `onnxruntime-tidl` 1.15.0 distribution (import `onnxruntime`), and the existing TI native libraries. TI's optional wrapper is pinned in the bundle at `bb029fb79929e0fc0c2c13d2d40b13237eabbca1`. For a separate package-manager deployment, lock and hash the additional declared dependencies `coloredlogs`, `flatbuffers`, `packaging`, `protobuf`, and `sympy`, plus their transitive dependencies.
- The SDK also includes the native Python API `tidlruntime` 0.1.0 and the TFLite and TVM packages. The existing ONNX validation needed none of those packages, `onnx`, or OpenCV. It consumes the existing raw float32 input. [TI release README](https://github.com/TexasInstruments/edgeai-tidl-tools/blob/11_02_04_00/README.md) · [TI setup source](https://github.com/TexasInstruments/edgeai-tidl-tools/blob/11_02_04_00/scripts/setup/update_target.sh) · [Validation probe](probe.py)

## 3. Official binaries and provenance

| Candidate | Availability and SHA256 |
|---|---|
| PSDK Linux 11.02.00.04 J721E ADAS RootFS | `sdk_original/` contains `tisdk-adas-image-j721e-evm.tar.xz` under the filename listed by TI. Local SHA256 is `a20bc91e370a23e7e81f03a9c879282f373382614f183987eebf06a2233d5e4f`. The local digest matches TI's published checksum. [Release](https://www.ti.com/tool/download/PROCESSOR-SDK-LINUX-J721E/11.02.00.04) · [RootFS download](https://dr-download.ti.com/software-development/software-development-kit-sdk/MD-U6uMjOroyO/11.02.00.04/tisdk-adas-image-j721e-evm.tar.xz) |
| Existing validation bundle | `python-ort-bbai64.tar.gz` preserves the installed `usr/lib/python3.12` tree and interpreter from the RootFS. SHA256 `de0b20d124b3a7927ec5e46f749a24d0d777368ff940181877b4c695d3636ef3` matches the recorded digest. [Extraction recipe](prepare.sh) · [Recorded digest](python-ort-bbai64.tar.gz.sha256) |
| Standalone TI wheel | The tagged script names `onnxruntime_tidl-1.15.0-cp312-cp312-linux_aarch64.whl`. TI server GETs for `ARAGO/11_0`, `11_1`, and the inferred `11_2` path each returned HTTP 404 after redirect. No wheel or corresponding digest was obtained. The tagged script sets `REL=11_02_04_00` but its version guard accepts only `11_02_03_00`. [11_1 candidate URL](https://software-dl.ti.com/jacinto7/esd/tidl-tools/11_02_04_00/OSRT_TOOLS/ARM_LINUX/ARAGO/11_1/onnxruntime_tidl-1.15.0-cp312-cp312-linux_aarch64.whl) · [Tagged source](https://github.com/TexasInstruments/edgeai-tidl-tools/blob/11_02_04_00/scripts/setup/update_target.sh) |
| Standard PyPI ORT 1.15.0 | The example ARM64 wheel targets CPython 3.11, with PyPI-published SHA256 `99c34478cf34d64d72ed5fb0642c9e19d1bc1a42be9ffeda31420dc23a4d0af2`. The TIDL EP comes from TI's fork, so the PyPI package was excluded. [PyPI release](https://pypi.org/project/onnxruntime/1.15.0/) |

The search covered the RTOS 11.02.00.06 installation tree, project staging, filenames in the local SDK, Downloads and flash image directories, and the full RootFS archive listing. It located no separate Linux SDK installation tree or standalone TI wheel. The RootFS contains an ensurepip wheel and the installed TI ORT module and `.dist-info`. Flash images from other releases and x86 host packages were outside the selected candidate. [TI SDK components](https://software-dl.ti.com/jacinto7/esd/processor-sdk-rtos-jacinto7/11_02_00_06/exports/docs/psdk_rtos/docs/user_guide/sdk_components_j721e.html)

## 4. Binary compatibility

The validation bundle passed its internal checksum manifest. Direct extraction from the original RootFS confirmed the pybind digest and both `WHEEL` tags. The following results come from `readelf -h -d -V` on the installed tree and staging. The key files are ELF64 AArch64. The installed ORT and NumPy `WHEEL` entries say `cp312-cp312-linux_x86_64`, which conflicts with their ELF headers. NumPy's extension filename includes `cpython-312-aarch64-linux-gnu`, and the prior on-board import succeeded with this bundle. Use the installed tree. If a standalone wheel becomes available, check its filename, internal tags, ELF headers, and hash independently.

| File | Highest required symbol versions | Dynamic dependencies and search paths |
|---|---|---|
| `python3.12`, `libpython3.12.so.1.0` | GLIBC 2.34 / 2.38 | Executable uses libpython and libc. Libpython uses libm and libc. No RPATH/RUNPATH |
| `onnxruntime_pybind11_state.so` | GLIBC 2.38, GLIBCXX 3.4.29, CXXABI 1.3.13 | librt, libstdc++, libm, libgcc_s, libc. RUNPATH `$ORIGIN` |
| `libonnxruntime_providers_shared.so` | GLIBC 2.17 | libstdc++, libm, libgcc_s, libc. RUNPATH `$ORIGIN` |
| NumPy `_multiarray_umath` | GLIBC 2.38 | libm, libgcc_s, libc. No RPATH/RUNPATH |
| C++ `libonnxruntime.so.1.15.0` | GLIBC 2.38, GLIBCXX 3.4.29, CXXABI 1.3.11 | Same system SONAME list as pybind. RUNPATH `$ORIGIN` |
| `libtidl_onnxrt_EP.so.1.0` | GLIBC 2.38, GLIBCXX 3.4.32 | libstdc++, libm, libgcc_s, libc. No RPATH/RUNPATH |
| `libvx_tidl_rt.so.1.0` | GLIBC 2.17, GLIBCXX 3.4.32 | RPMsg, Vision Apps, librt and common C/C++ libraries. No RPATH/RUNPATH |
| `libtivision_apps.so.11.2.0` | GLIBC 2.38, GLIBCXX 3.4.32 | RPMsg, EGL, GLESv2, GBM, pthread, librt and common C/C++ libraries. No RPATH/RUNPATH |
| Staging `libti_rpmsg_char.so.0.6.10` | GLIBC 2.33 | libc. No RPATH/RUNPATH |

The Python binding embeds the ORT Core. The Python package has no separate Core library and pybind has no `DT_NEEDED` entry for `libonnxruntime.so`. Its SHA256 is `360c3fe1b990b17a2b00e96ecc682d046655f1a1678471434b5a59be9040ac9b`, confirmed against the RootFS archive. The `dlopen/dlsym` imports and the `libtidl_onnxrt_EP.so` string support late loading of the EP. The SDK EP source loads `libvx_tidl_rt.so` with `RTLD_LAZY | RTLD_GLOBAL` and looks up native symbols. The native runtime's `DT_NEEDED` entries lead to Vision Apps and RPMsg. [SDK EP source](../../sdk_original/c7x-mma-tidl/arm-tidl/onnxrt_ep/src/onnxrt_ep.cpp)

## 5. Expected issues and mitigations

- The current glibc and GLIBCXX exports cover the observed version floors. Verify actual loader resolution, transitively loaded libraries, delayed loads, and the additional CPython standard-library extensions used at runtime. `$ORIGIN` RUNPATH does not propagate to every transitive dependency. The system ORT 1.21 provider library shares a name with the TI copy, which makes loader evidence important.
- Follow the established process-local `LD_LIBRARY_PATH` order of diagnostic-lib, staging/lib, and SDK Python lib. Set `PYTHONHOME` to the private `usr` root and set `PYTHONNOUSERSITE=1`. Clear inherited `LD_PRELOAD`, `PYTHONPATH`, and `SKIP_TIOVX_INIT`. [Existing runner](run.sh)
- The user runs the future hardware tests with the established diagnostic permissions. Stop and retain results if device access, DSP state, library hashes, or the C++ baseline diverge.
- The official SDK installation tree is available, so source-build research is deferred. If the SDK binaries prove unusable, investigate the matching TI 1.15.0 fork commit, the TIDL EP build settings, the AArch64 sysroot, the CPython 3.12 and NumPy ABIs, and a reproducible wheel build using `--parallel 32` or the build tool's equivalent.

## 6. Follow-up implementation and exit criteria

| Step | Location and exit criteria |
|---|---|
| 1. Pin the candidate | On the host, validate the existing bundle SHA256 and internal `SHA256SUMS` in a fresh directory. Record the RootFS path and package and ELF hashes. Reuse the verified bundle if its hashes match. [Existing preparation guide](README-en.md) |
| 2. Reproduce the current-boot baseline | The user runs the existing C++ repeat runner and Native smoke check on the board. Record the model/input/artifact hashes, DT, C71x state, library paths and logs. Require C++ exit 0, one warm-up plus ten measured runs, CPU maximum absolute error ≤ 1.0 at each call, zero drift, and a positive TIDL subgraph interval. [C++ repeat command](../docs/repeat-validation-en.md) · [Native check](../../tidl/README-en.md) |
| 3. Stage privately and import | The user unpacks the bundle to a dedicated directory and uses the process environment from the existing `run.sh`. Under the ordinary account check the absolute interpreter and module paths, CPython 3.12.12, NumPy 1.26.4, ORT 1.15.0, and `TIDLExecutionProvider` in `get_available_providers()`. System `python3` must still report 3.13.5 before and after the check. |
| 4. Verify Python acceleration | Reuse `~/models/resnet18/{model.onnx,artifacts/,input.f32}`. Read little-endian float32 using the model's input name and static shape. Create CPU-only and TIDL-first sessions with `artifacts_folder`, check initial provider selection and disable runtime fallback. Require completed EP invocations, graph/offload logs, and `get_TI_benchmark_data()` pairs `ts:subgraph_*_proc_start/end` with end > start on every call. Check for stale timestamps across calls. |
| 5. Verify outputs, repeats and wrapper | Use the C++ test input for one warm-up and ten measured calls. Require identical CPU/TIDL shape and dtype, finite values, maximum absolute error ≤ 1.0, and zero drift. The prior Python run measured 0.7222270966 with identical outputs across all four cases. Capture a current C++ output array for direct comparison if available. Start with A (conservative settings), then B (intra-op 1), the wrapper, and C (defaults) if needed, each in a separate process. Retain module paths, provider order, errors, drift, timing pairs, exit codes, and output hashes. [Existing execution and collection guide](README-en.md) |
| 6. Regressions and recovery | After Python exits, the user reruns Native and C++ on the same boot. Apply the same criteria and compare model, artifact and library hashes. On failure collect before/after state and logs on the host and stop additional Python runs. Exit the private runtime and have the user clean up its results directory to return to the established execution path. |

## 7. Open verification items

Native, C++ and Python inference on the current Debian 13.8/VXE DT boot, actual provider and native library mappings, and a confirmed standalone wheel URL and contents remain open. The historical result covers a short functional test on one ResNet18 model and input. Other models, long-duration and concurrent inference, and product-level accuracy and performance are outside that evidence.
