# INKF Decoder

Convert INKF `.ink` drawings to SVG. The decoder uses a stroke layout reverse-engineered from the two sample files in this repository. It requires Python 3.8 or later and has no runtime dependencies.

## Usage

Run from the project directory with uv.

```sh
uv run inkf-decode examples/in/Planet.ink planet.svg
```

The output path is optional. The decoder defaults to the input path with an `.svg` suffix. Once installed, the package also supports `python -m inkf_decoder`.

## Sample verification

Running the decoder on the two original files in `examples/in` reproduces both SVGs in `examples/out` byte for byte. In each file the declared payload ends at EOF, the first stroke begins at offset 32, and every decoded stroke contains a whole number of coordinate pairs.

| Input | Reconstructed SVG | File bytes | Payload bytes | Decoded strokes | Single-point strokes |
|---|---|---:|---:|---:|---:|
| [AuguriNatale.ink](examples/in/AuguriNatale.ink) | [AuguriNatale SVG](examples/out/auguri_natale_reconstructed.svg) | 6,758 | 6,726 | 186 | 8 |
| [Planet.ink](examples/in/Planet.ink) | [Planet SVG](examples/out/planet_reconstructed.svg) | 8,206 | 8,174 | 120 | 13 |

## File header

Offsets are in bytes from the beginning of the file. The two headers differ only in the payload length.

| Offset | Bytes | Observed value or interpretation |
|---|---:|---|
| 0x00 | 4 | All zero |
| 0x04 | 4 | ASCII `INKF` |
| 0x08 | 4 | `00 00 01 00`, read as version 0x00010000 in little-endian order |
| 0x0c | 4 | `08 00 40 01`, purpose unknown |
| 0x10 | 4 | Payload length in bytes, unsigned little-endian |
| 0x14 | 12 | All zero |
| 0x20 | | Start of payload |

## Stroke layout

| Offset within stroke | Field | Decoder interpretation |
|---|---|---|
| 0–1 | Sync | `7f 02` |
| 2–3 | Marker pair | Retained as two raw bytes |
| 4 | Tool | One byte, used by the SVG renderer to select a width |
| 5–6 | Initial x | Unsigned 16-bit big-endian |
| 7–8 | Initial y | Unsigned 16-bit big-endian |
| 9 onward | Coordinate pairs | Signed 8-bit x and y increments, relative to the preceding point |

For example, `7f 02 00 ff 00 00 4f 00 85 f9 06` starts at (79, 133). The first delta, `f9 06`, adds (−7, 6), giving (72, 139). A nine-byte stroke contains only its initial point.

## Finding stroke boundaries

The decoder scans every payload byte for `7f 02`. It accepts a candidate when at least nine bytes remain and byte 4 relative to the candidate is `00`, `ff`, or `80`. It accepts any marker pair. The next accepted candidate, or the end of the payload, ends the stroke.

| Input | Marker pairs at decoded boundaries (hex) |
|---|---|
| AuguriNatale | `00 00`, `00 ff`, `80 00` |
| Planet | `00 00`, `00 ff`, `ff ff`, `80 80` |

This boundary rule is empirical. A matching sequence inside coordinate data could split a stroke, and an unfamiliar tool byte could cause the decoder to miss a boundary. The parser silently skips records shorter than nine bytes and ignores an unpaired final byte. Whole coordinate pairs throughout both samples support the chosen boundaries, but cannot establish that the rule works for other files.

## Rendering and interpretation

The renderer draws black paths with round caps and joins. It assigns width 1.7 to tool byte `00` and width 2 to `ff` and `80`. It draws isolated points as circles whose radius equals the chosen width. These are rendering choices. The original meanings of the marker and tool bytes, including any relationship to color, pen width, pressure, or timing, remain unknown.
