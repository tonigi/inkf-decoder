from pathlib import Path

MAGIC = b"INKF"
SYNC = b"\x7f\x02"
OBSERVED_BLUE_VALUES = {0x00, 0xff, 0x80}

def s8(b):
    return b - 256 if b >= 128 else b

def find_record_starts(data, payload_start, payload_end):
    """Find likely stroke headers using the blue values seen in the samples."""
    starts = []
    for i in range(payload_start, payload_end - 8):
        if data[i:i+2] != SYNC:
            continue
        if data[i+4] not in OBSERVED_BLUE_VALUES:
            continue
        starts.append(i)

    starts.append(payload_end)
    return starts


def decode_record(data, p, q):
    if q - p < 9:
        return None

    rgb = tuple(data[p+2:p+5])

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
        "rgb": rgb,
        # Keep the original fields for callers of parse().
        "marker": rgb[:2],
        "tool": rgb[2],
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

def to_svg(parsed, out_path, draw_single_points=True, *, color_order="rgb"):
    """Render RGB strokes by default. Pass None for legacy black ink."""
    if color_order not in (None, "rgb", "bgr"):
        raise ValueError("color_order must be 'rgb', 'bgr', or None")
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
        rgb = st.get("rgb")
        if rgb is None:
            rgb = (*st["marker"], st["tool"])
        color = "black"
        width = 2
        if color_order:
            channels = bytes(rgb)
            if color_order == "bgr":
                channels = channels[::-1]
            color = "#" + channels.hex()
        elif rgb[2] == 0:
            # Reproduce the original monochrome renderer's width heuristic.
            width = 1.7
        if len(pts) == 1:
            if draw_single_points:
                x, y = pts[0]
                parts.append(f'<circle cx="{x}" cy="{y}" r="{width}" fill="{color}"/>')
            continue

        d = "M " + " L ".join(f"{x},{y}" for x, y in pts)
        parts.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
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
            color = bytes(st["rgb"]).hex()
            print(
                f"long offset=0x{st['offset']:x} rgb=#{color} "
                f"points={len(st['points'])} bounds=({min(xs)},{min(ys)})-({max(xs)},{max(ys)})"
            )
