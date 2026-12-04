from pathlib import Path

MAGIC = b"INKF"
SYNC = b"\x7f\x02"
KNOWN_TOOLS = {0x00, 0xff, 0x80}

def s8(b):
    return b - 256 if b >= 128 else b

def find_record_starts(data, payload_start, payload_end):
    """Find structural stroke records.

    Earlier versions treated only 7f 02 00 00 and 7f 02 00 ff as record
    starts.  The note sample shows that the real sync is 7f 02, followed by
    two marker/class bytes.  Planet.ink also uses 7f 02 ff ff and
    7f 02 80 80 in the middle of what otherwise looked like over-long
    drifting strokes.

    We avoid coordinate min/max tests here.  The only structural validation is
    that the byte after the 4-byte marker is a known tool/style byte and that
    enough bytes remain for tool + x16 + y16.
    """
    starts = []
    for i in range(payload_start, payload_end - 8):
        if data[i:i+2] != SYNC:
            continue
        if data[i+4] not in KNOWN_TOOLS:
            continue
        starts.append(i)

    # Preserve order and remove accidental duplicates.
    out = []
    seen = set()
    for p in starts:
        if p not in seen:
            out.append(p)
            seen.add(p)
    out.append(payload_end)
    return out

def decode_record(data, p, q):
    if q - p < 9:
        return None

    marker_a = data[p+2]
    marker_b = data[p+3]
    tool = data[p+4]

    x = (data[p+5] << 8) | data[p+6]
    y = (data[p+7] << 8) | data[p+8]

    pts = [(x, y)]
    k = p + 9
    while k + 1 < q:
        x += s8(data[k])
        y += s8(data[k + 1])
        pts.append((x, y))
        k += 2

    return {
        "offset": p,
        "marker": (marker_a, marker_b),
        "tool": tool,
        "points": pts,
        "raw_len": q - p,
    }

def parse(path):
    data = Path(path).read_bytes()
    if data[4:8] != MAGIC:
        raise ValueError("not an INKF file")

    payload_size = int.from_bytes(data[16:20], "little")
    payload_start = 32
    payload_end = min(len(data), payload_start + payload_size)

    starts = find_record_starts(data, payload_start, payload_end)

    strokes = []
    for idx, p in enumerate(starts[:-1]):
        st = decode_record(data, p, starts[idx + 1])
        if st is not None:
            strokes.append(st)

    return {
        "version": int.from_bytes(data[8:12], "little"),
        "payload_size": payload_size,
        "strokes": strokes,
    }

def to_svg(parsed, out_path, draw_single_points=True):
    # No ad-hoc coordinate plausibility filter. Everything structurally parsed
    # is rendered and contributes to the viewBox.
    drawable = [st for st in parsed["strokes"] if st["points"]]
    if not drawable:
        raise ValueError("no strokes")

    xs = [x for st in drawable for x, y in st["points"]]
    ys = [y for st in drawable for x, y in st["points"]]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{minx-20} {miny-20} {maxx-minx+40} {maxy-miny+40}">',
        '<rect x="-10000" y="-10000" width="20000" height="20000" fill="white"/>',
    ]

    for st in drawable:
        pts = st["points"]
        width = 2 if st["tool"] in (0xff, 0x80) else 1.7
        if len(pts) == 1:
            if draw_single_points:
                x, y = pts[0]
                parts.append(f'<circle cx="{x}" cy="{y}" r="{width}" fill="black"/>')
            continue

        d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
        parts.append(
            f'<path d="{d}" fill="none" stroke="black" stroke-width="{width}" '
            f'stroke-linecap="round" stroke-linejoin="round"/>'
        )

    parts.append("</svg>")
    Path(out_path).write_text("\n".join(parts), encoding="utf-8")

def dump_summary(parsed):
    print(f"version={parsed['version']} payload={parsed['payload_size']} strokes={len(parsed['strokes'])}")
    for st in parsed["strokes"]:
        if len(st["points"]) > 150:
            xs = [x for x, y in st["points"]]
            ys = [y for x, y in st["points"]]
            marker = " ".join(f"{b:02x}" for b in st["marker"])
            print(
                f"long offset=0x{st['offset']:x} marker={marker} tool=0x{st['tool']:02x} "
                f"points={len(st['points'])} bounds=({min(xs)},{min(ys)})-({max(xs)},{max(ys)})"
            )

if __name__ == "__main__":
    import sys
    inp = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else str(Path(inp).with_suffix(".svg"))
    parsed = parse(inp)
    dump_summary(parsed)
    to_svg(parsed, out)
    print(out)
