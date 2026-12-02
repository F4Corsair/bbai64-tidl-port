# Python TIDL port validation on Debian 13.8

[한국어](debian13.8-validation-ko.md)

This guide records usage and hardware results for the TIDL Python runtime on Debian 13.8. See the [preanalysis](preanalysis-en.md) and [candidate patch](debian13.8-validation.patch) for the SDK and ABI evidence and bundle changes.

## Persistent Python path on the board

On 2026-12-02, the verified bundle was staged at `/home/debian/.local/opt/tidl-python/3.12.12`. A fresh login finds `~/.local/bin/python3.12` through the existing `~/.profile`. The launcher sets the TI library path and defaults to `SOC=J721E` for its process. Checks confirmed CPython 3.12.12, NumPy 1.26.4, TI ORT 1.15.0 and TIDL EP registration. System `python3` and `python3.13` still report 3.13.5. The ordinary account passed runtime import. To roll back, remove the launcher and its versioned directory from the user home.

For privileged runs, the board also has `/usr/local/bin/python3.12` and a root-owned runtime at `/usr/local/lib/tidl-python-3.12.12`. The command `sudo python3.12 -V` reports 3.12.12. This installation uses separate, checksum-verified copies of the TI libraries. Remove these two administrative installation paths to roll back.

## Official YOLO7 example

Run on the board from the example directory with the existing model, compiled artifacts and inputs in place. Preserve prior `outputs/yolo7/offload` files separately if needed for comparison.

```bash
cd ~/tidl/runtimes/examples/python/basic_example
python3 -V
python3.12 -V
sudo python3.12 -V
sudo python3.12 ./basic_example.py --infer --models yolo7 --verbose
```

The ordinary account loaded the TI EP and assigned all 338 nodes to TIDL. Vision Apps then failed to open `/dev/mem` and the dedicated DMA heap, and ORT reported `Create state function failed`. The board had `root:kmem 0640` on `/dev/mem` and `root:root 0600` on the heap. The privileged comparison passed DMA heap and IPC initialization. The same model exited 0, offloaded 338/338 nodes, processed 20 frames and reported saving results to `outputs/yolo7/offload`. Reported mean total and subgraph times were 40.64 ms and 38.47 ms for that run. The user subsequently confirmed the PATH-based command above on the board. [Ordinary account log](board-results.BXW9Wd/yolo7.log) · [Device permissions](board-results.BXW9Wd/access.log) · [Privileged comparison log](board-results.BXW9Wd/yolo7-sudo.log)

Device permissions and sudo configuration were preserved. Concurrent Python inference and VXE encoding, unprivileged acceleration, and full Debian 13.8 reproduction from a stock image remain open.

## Debian 13.8 Python hardware result

On `tidl-kernel-test-3`, an unprivileged import confirmed CPython 3.12.12, NumPy 1.26.4, TI ORT 1.15.0, and TIDL EP registration. The delegated sudo run exercised Native and C++ before and after the isolated Python trial. Native initialization and teardown passed both times. Both C++ trials completed one warm-up and ten measured calls with maximum absolute error 0.722227 and zero drift.

A, B, C, and the official wrapper each completed 11 calls with 11 graph markers and advancing TIDL benchmark timestamps. Drift and the maximum difference from A were zero. The four output files had identical hashes. The mappings show private pybind, staged TI provider, TIDL RT and Vision Apps, and RPMsg 0.6.11 from diagnostic-lib. System Python and model checksum results matched before and after.

The collected archive is `board-results.800dz8/results.tar` with SHA256 `a1233bf2a32127b0da3357b0fa67471670c65dbf4778109c8bc36b98198b50a8`. Both C++ diagnostic manifests passed. The four Python cases and both Native/C++ regressions also passed on the [VXE boot](vxe-ab-en.md).

## First hardware result

On Debian 13.8 with `tidl-vxe-test`, Native initialization passed. The single-threaded C++ probe created the TIDL session, assigned 49/49 nodes to TIDL, verified the graph, and completed CPU inference. Its last marker was immediately before the first `target.Run()`. The probe timed out after 120 seconds with no EP Invoke marker. C71x state and the RPMsg device list matched before and after, and both C71x traces were empty. Python did not run. All 45 diagnostic checksums matched after remapping the original board paths to the local extraction directory.

The user reported successful Native initialization on Debian 13.8 with tidl-kernel-test-3. All 45 diagnostic checksums in bbai64-tidl-control.SkmBbI.tar matched. C++ exited 0 with one warm-up and ten measured calls, maximum absolute error 0.722227, zero drift, and a mean of 5.82137 ms. C71x was running before and after. Use this boot for Python validation. [VXE comparison](vxe-ab-en.md)

## Verify and transfer the candidate from the host

Run the following on the host to verify the candidate and copy it to a fresh board scratch directory. The user performs the board work with the established diagnostic sudo permissions. Keep streaming and other DSP workloads idle during this run.

```bash
cd /home/corsair/Documents/sdk/ti_sdk_lab/bbai64-porting/python-ort-validation
printf '%s  %s\n' 34d03312cd53ebdf9632924e47afa09b17692aeadbe1c18e79086efae8a34c6b python-ort-debian13.8.tar.gz |
    sha256sum -c -
remote=$(ssh beagle 'mktemp -d /tmp/bbai64-python13.8.XXXXXX')
scp python-ort-debian13.8.tar.gz "beagle:$remote/"
ssh -t beagle "cd '$remote' && exec bash --noprofile --norc"
```

## Validate on the board

Run this in the board shell. The initial Native/C++ baseline must pass before Python starts. After a Python failure, the post-run check captures the same baseline once for comparison. If the runner reports a C71x state change, stop and collect the results.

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

## Pass criteria

- Native must pass DSO loading and Vision Apps initialization and teardown. Both C++ runs must exit 0 and show one warm-up plus ten measured calls, maximum absolute CPU error ≤ 1.0, zero drift, and a positive TIDL processing interval on each call.
- Python must import CPython 3.12.12, NumPy 1.26.4 and TI ORT 1.15.0 with the TIDL EP registered. Require exit 0 and final stage `pass` for A, B and the official wrapper in `cases.tsv`. C is informational. The runner exit code alone cannot establish wrapper success.
- Each passing case must show EP calls, graph logs, 11 output comparisons, zero drift, advancing benchmark timestamps, and zero difference from A in `comparison.log`.
- In `loaded_libraries`, expect pybind from the private runtime, TIDL EP, TIDL RT and Vision Apps from staging, and RPMsg from diagnostic-lib. If the shared provider is loaded, it must come from staging or the private runtime. Investigate any Debian ORT 1.21 or separate ORT Core mapping.

## Collect results on the host

Collect the new run directory even after a failure. The user can remove the scratch directory after collection. This procedure validates the Python port on the current boot. Full project reproduction on Debian 13.8 and the documentation baseline switch follow separately.

On the board, create the archive from the ordinary user shell. `sudo tar` reads the root-owned diagnostics and shell redirection writes to the user-owned archive.

```bash
work=/tmp/bbai64-python13.8.REPLACE
archive=$(mktemp /tmp/bbai64-python13.8-results.XXXXXX.tar)
sudo tar -C "$work" --exclude='./python-ort-debian13.8.tar.gz' \
    --exclude='./runtime/usr' --exclude='./runtime/results.*/*/artifacts' \
    -cf - . > "$archive" && printf '%s\n' "$archive"
```

On the host, set `remote_archive` to the path printed above.

```bash
remote_archive=/tmp/bbai64-python13.8-results.REPLACE.tar
local_run=$(mktemp -d "$PWD/board-results.XXXXXX")
scp "beagle:$remote_archive" "$local_run/results.tar"
tar -tf "$local_run/results.tar"
printf '%s\n' "$local_run/results.tar"
```
