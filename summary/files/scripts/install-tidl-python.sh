#!/usr/bin/env bash
# Installs the verified SDK interpreter and TI libraries without changing system Python.
set -euo pipefail

[[ $# == 2 && $EUID == 0 && $(uname -m) == aarch64 ]] || {
    echo "Usage on the AArch64 board: sudo bash $0 BUNDLE PORTING_DIRECTORY" >&2
    exit 2
}
bundle=$(realpath "$1")
port=$(realpath "$2")
prefix=/opt/tidl-python/3.12.12
entry=/usr/local/bin/python3.12
for path in "$prefix" "$entry"; do
    [[ ! -e $path && ! -L $path ]] || { echo "Already exists: $path" >&2; exit 2; }
done

install -d -m 755 /opt/tidl-python
stage=$(mktemp -d /opt/tidl-python/.stage.XXXXXX)
launcher=$(mktemp /usr/local/bin/.tidl-python.XXXXXX)
trap 'rm -f -- "$launcher"; rm -rf -- "$stage"' EXIT
install -m 600 "$bundle" "$stage/runtime.tar.gz"
(
    cd "$stage"
    sha256sum -c - <<'HASH'
34d03312cd53ebdf9632924e47afa09b17692aeadbe1c18e79086efae8a34c6b  runtime.tar.gz
HASH
    tar --no-same-owner -xzf runtime.tar.gz
    sha256sum --quiet -c SHA256SUMS
    rm runtime.tar.gz

    mkdir ti-lib
    cd ti-lib
    install -m 644 "$port/staging/lib/"{libonnxruntime_providers_shared.so,libtidl_onnxrt_EP.so.1.0,libvx_tidl_rt.so.1.0,libtivision_apps.so.11.2.0} .
    install -m 644 "$port/rpmsg-work/diagnostic-lib/libti_rpmsg_char.so.0" .
    sha256sum -c - <<'HASHES'
7ab90d3fe17357b7abbec6aade53b4f8ea2a70552520a62fd8f381b4cea8f8b8  libonnxruntime_providers_shared.so
0104aa83432d9d7654110191bdb3ea6e203fc283f2e2e02b26c33c979539e95d  libtidl_onnxrt_EP.so.1.0
c146607ce921914a0c55f9026cdef35ca569c3c67d14627f420a88a1474cb35e  libvx_tidl_rt.so.1.0
1afcda867647d8ed4d1497739ce1eb1cd6f0fceb27b682e31e4f585c96741231  libtivision_apps.so.11.2.0
8b1a963e53e5ccf268fce2f60cae5bce072f90e49d17dcd50f45e0e0d118270a  libti_rpmsg_char.so.0
HASHES
    ln -s libtidl_onnxrt_EP.so.1.0 libtidl_onnxrt_EP.so
    ln -s libvx_tidl_rt.so.1.0 libvx_tidl_rt.so
)
chmod -R go-w "$stage"
chmod 755 "$stage"
cat > "$launcher" <<'SH'
#!/bin/sh
set -eu
prefix=/opt/tidl-python/3.12.12
unset PYTHONPATH LD_PRELOAD SKIP_TIOVX_INIT
export PYTHONHOME="$prefix/usr" PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export LD_LIBRARY_PATH="$prefix/ti-lib:$prefix/usr/lib"
export SOC="${SOC:-J721E}"
exec "$prefix/usr/bin/python3.12" "$@"
SH
chmod 755 "$launcher"

env -u PYTHONPATH -u LD_PRELOAD PYTHONHOME="$stage/usr" PYTHONNOUSERSITE=1 \
    PYTHONDONTWRITEBYTECODE=1 LD_LIBRARY_PATH="$stage/ti-lib:$stage/usr/lib" \
    "$stage/usr/bin/python3.12" -c '
import ctypes, sys, numpy, onnxruntime as ort
assert sys.version_info[:3] == (3, 12, 12)
assert numpy.__version__ == "1.26.4" and ort.__version__ == "1.15.0"
assert "TIDLExecutionProvider" in ort.get_available_providers()
ctypes.CDLL("libtidl_onnxrt_EP.so")
ctypes.CDLL("libvx_tidl_rt.so")
'
mv -Tn -- "$stage" "$prefix"
test ! -e "$stage"
ln -- "$launcher" "$entry"
