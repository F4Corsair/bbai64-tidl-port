#!/usr/bin/env bash
# User-run external module build using the existing tidl3 kernel output.
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: bash $0 NEW_OUTPUT_DIRECTORY" >&2
    exit 2
fi

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
project=$(cd -- "$here/.." && pwd)
kernel=$project/bbai64-porting/kernel-work/out-tidl3
revision=0bcbb20af32ea13275b452f0e84f5a49966d0bf6
release=6.18.39-arm64-k3-r47-tidl3
cross=${CROSS_COMPILE:-aarch64-linux-gnu-}

test "$(cat "$kernel/include/config/kernel.release")" = "$release"
test -s "$kernel/Module.symvers"
command -v modinfo >/dev/null
compiler=$("${cross}gcc" --version)
grep -Fxq "CONFIG_CC_VERSION_TEXT=\"${compiler%%$'\n'*}\"" "$kernel/.config"

mkdir -- "$1"
out=$(cd -- "$1" && pwd)
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
git clone --quiet --branch scarthgap/k6.12 \
    https://git.ti.com/git/multimedia/img-vxe-vxd.git "$work/src"
git -C "$work/src" checkout --quiet --detach "$revision"
dtc=$kernel/scripts/dtc
base=$project/staging/dt/k3-j721e-bbai64-tidl-candidate.dtb
"$dtc/dtc" -q -@ -I dts -O dtb -o "$work/vxe.dtbo" "$here/k3-j721e-bbai64-vxe.dtso"
"$dtc/fdtoverlay" -i "$base" -o "$out/bbai64-tidl-vxe.dtb" "$work/vxe.dtbo"

(
    cd -- "$work/src"
    make -j32 ARCH=arm64 CROSS_COMPILE="$cross" KERNEL_DIR="$kernel" build
) 2>&1 | tee "$out/build.log"

vermagic=$(modinfo -F vermagic "$work/src/vxe-enc.ko")
test "${vermagic%% *}" = "$release"
cp -- "$work/src/vxe-enc.ko" "$out/"
modinfo "$out/vxe-enc.ko" > "$out/modinfo.txt"
(cd -- "$out" && sha256sum vxe-enc.ko bbai64-tidl-vxe.dtb > SHA256SUMS)
