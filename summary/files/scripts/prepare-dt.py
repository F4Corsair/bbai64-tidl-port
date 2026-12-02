#!/usr/bin/env python3
"""Generate and validate a candidate DTB from the surveyed BBAI64 boot DTB."""
import argparse
import re
import struct
import subprocess
from pathlib import Path

U32 = struct.Struct(">I")


def cells(*values):
    return struct.pack(f">{len(values)}I", *values)


def read_dtb(blob):
    magic, total, start, strings, reservations, version, _, cpu, slen, dlen = struct.unpack_from(">10I", blob)
    if magic != 0xd00dfeed or version != 17 or total > len(blob):
        raise ValueError("Unsupported DTB header")
    cursor = reservations
    entries = []
    while True:
        entry = struct.unpack_from(">QQ", blob, cursor)
        cursor += 16
        if entry == (0, 0):
            break
        entries.append(entry)
    nodes, stack = {}, []
    cursor = start
    while cursor < start + dlen:
        tag, = U32.unpack_from(blob, cursor)
        cursor += 4
        if tag == 1:
            end = blob.index(0, cursor)
            stack.append(blob[cursor:end].decode())
            nodes["/".join(stack) or "/"] = {}
            cursor = (end + 4) & ~3
        elif tag == 2:
            stack.pop()
        elif tag == 3:
            size, off = struct.unpack_from(">II", blob, cursor)
            cursor += 8
            if off >= slen:
                raise ValueError("Invalid property name offset")
            end = blob.index(0, strings + off)
            nodes["/".join(stack) or "/"][blob[strings+off:end].decode()] = blob[cursor:cursor+size]
            cursor = (cursor + size + 3) & ~3
        elif tag == 9 and not stack:
            return nodes, entries, cpu
        elif tag != 4:
            raise ValueError(f"Unexpected DT token {tag}")
    raise ValueError("Missing FDT_END")


def write_dtb(nodes, entries, cpu):
    names = {}
    strings = bytearray()
    children = {node: [] for node in nodes}
    for node in nodes:
        if node != "/":
            children[node.rsplit("/", 1)[0] or "/"].append(node)
    body = bytearray()

    def emit(node):
        body.extend(cells(1) + node.rsplit("/", 1)[-1].encode() + b"\0")
        body.extend(b"\0" * (-len(body) % 4))
        for name, value in nodes[node].items():
            if name not in names:
                names[name] = len(strings)
                strings.extend(name.encode() + b"\0")
            body.extend(cells(3, len(value), names[name]) + value)
            body.extend(b"\0" * (-len(body) % 4))
        for child in children[node]:
            emit(child)
        body.extend(cells(2))

    emit("/")
    body.extend(cells(9))
    reserve = b"".join(struct.pack(">QQ", *entry) for entry in [*entries, (0, 0)])
    start = 40 + len(reserve)
    stroff = start + len(body)
    return cells(0xd00dfeed, stroff + len(strings), start, stroff, 40,
                 17, 16, cpu, len(strings), len(body)) + reserve + body + strings


CORES = {
    "dsp@4d80800000": (0xa9000000, 0xa8100000, "c6x_1"),
    "dsp@4d81800000": (0xa8000000, 0xa9100000, "c6x_2"),
    "dsp@64800000": (0xb2000000, 0xb2100000, "c7x_1"),
    "r5f@5c00000": (0xa2000000, 0xa2100000, "mcu2_0"),
    "r5f@5d00000": (0xa4000000, 0xa4100000, "mcu2_1"),
    "r5f@5e00000": (0xa6000000, 0xa6100000, None),
    "r5f@5f00000": (0xa7000000, 0xa7100000, None),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("base", "sdk_map", "firmware_dir", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    nodes, reservations, cpu = read_dtb(args.base.read_bytes())
    original = {path: props.copy() for path, props in nodes.items()}
    assert b"beagle,j721e-beagleboneai64\0" in nodes["/"]["compatible"]
    assert nodes["/reserved-memory"]["#address-cells"] == cells(2)
    assert nodes["/reserved-memory"]["#size-cells"] == cells(2)
    handles = {p["phandle"]: n for n, p in nodes.items() if "phandle" in p}
    next_handle = max(int.from_bytes(h, "big") for h in handles) + 1
    core_paths = {name: next(n for n in nodes if n.endswith("/"+name)) for name in CORES}
    old = {handles[props[i:i+4]] for path in core_paths.values()
           for props in [nodes[path]["memory-region"]] for i in range(0, len(props), 4)}
    old.add(next(n for n in nodes if n.startswith("/reserved-memory/") and
                 nodes[n].get("reg", b"")[:8] == struct.pack(">Q", 0xaa000000)))
    for path in old:
        nodes[path]["status"] = b"disabled\0"
    regions = {}
    for name, properties in re.findall(r":\s*([\w@-]+)\s*\{([^}]+)\}", args.sdk_map.read_text()):
        raw = re.search(r"reg\s*=\s*<([^>]+)>", properties)
        if not raw:
            continue
        reg = cells(*(int(value, 0) for value in raw[1].split()))
        addr, size = struct.unpack(">QQ", reg)
        if addr < 0xa2000000:  # Preserve the existing MCU R5F pools.
            continue
        path = "/reserved-memory/" + name
        assert path not in nodes
        phandle = cells(next_handle)
        next_handle += 1
        props = {"reg": reg, "phandle": phandle}
        compatible = re.search(r'compatible\s*=\s*"([^"]+)"', properties)
        if compatible:
            props["compatible"] = compatible[1].encode() + b"\0"
        if "no-map;" in properties:
            props["no-map"] = b""
        alignment = re.search(r"alignment\s*=\s*<(\w+)>", properties)
        if alignment:
            props["alignment"] = cells(int(alignment[1], 0))
        nodes[path] = props
        regions[addr] = (phandle, size)
    for name, (dma, fw, suffix) in CORES.items():
        refs = regions[dma][0] + regions[fw][0]
        if suffix == "mcu2_0":
            refs += regions[0xe4000000][0] + regions[0xe4800000][0]
        nodes[core_paths[name]]["memory-region"] = refs
        if not suffix:
            continue
        elf = args.firmware_dir / f"vx_app_rtos_linux_{suffix}.out"
        loads = subprocess.check_output(["readelf", "-lW", elf], text=True)
        count = 0
        for row in loads.splitlines():
            parts = row.split()
            if not parts or parts[0] != "LOAD":
                continue
            da, size = int(parts[3], 16), int(parts[5], 16)
            if da == 0 and suffix.startswith("mcu") and size <= 0x8000:
                print(f"{suffix}: DA 0 TCM segment, runtime translation unverified")
                continue
            assert fw <= da and da + size <= fw + regions[fw][1], (suffix, row)
            count += 1
        assert count
        sections = subprocess.check_output(["readelf", "-SW", elf], text=True)
        assert int(re.search(r"\.resource_table\s+PROGBITS\s+([0-9a-f]+)", sections)[1], 16) == fw
        print(f"{suffix}: {count} DDR segments and resource table match")
    active = []
    ram = [(0x80000000, 0x100000000), (0x880000000, 0x900000000)]
    for path, props in nodes.items():
        if path.startswith("/reserved-memory/") and "reg" in props and props.get("status") != b"disabled\0":
            addr, size = struct.unpack(">QQ", props["reg"])
            assert any(a <= addr and addr+size <= b for a, b in ram), path
            active.append((addr, addr+size, path))
    active.sort()
    assert all(left[1] <= right[0] for left, right in zip(active, active[1:]))
    for a, size in reservations + [(0xf3e00000, 144 << 20)]:
        assert not any(start < a+size and a < end for start, end, _ in active
                       if a != start or a+size != end)
    assert all(nodes[n] == props for n, props in original.items()
               if n not in old and n not in core_paths.values())
    nodes["/chosen"]["bbai64-tidl-profile"] = b"psdk-11.02-candidate\0"
    result = write_dtb(nodes, reservations, cpu)
    assert read_dtb(result) == (nodes, reservations, cpu)
    args.output.write_bytes(result)
    print(f"{len(active)} active reservations; no overlaps; candidate written to {args.output}")


if __name__ == "__main__":
    main()
