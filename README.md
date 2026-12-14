# INKF Decoder

Convert Pocket PC handwriting and drawings from INKF `.ink` files to color SVG. The decoder requires Python 3.8 or later and has no runtime dependencies.

[![Planet reconstructed in RGB, with blue oceans, green land and yellow stars](examples/out/planet_reconstructed.svg)](examples/in/Planet.ink)

## File provenance

The application that created the two samples is unknown. They came from an iPAQ Pocket PC, using the stock note-taking software; ActiveSync may have played a role.

Seiko InkNote Manager 3.1, which also uses the `.ink` extension, was ruled out. In a static analysis, its desktop loader expects a different header (first byte `0x28` or `0xA8`), and no `INKF` signature appears in the unpacked installer. Installer SHA-256: `63a676afef6e15118ff5430d85b165683794bc9371ece7029d45702eedb5691e`.

The stock Notes application natively saves `.pwi` files, whose [reverse-engineered layout](https://github.com/aleko4embedded/pwi_decoder) differs from this one. A remaining lead is that Microsoft [listed INK](https://news.microsoft.com/source/2000/03/07/microsoft-unveils-integrated-e-mail-word-and-excel-for-the-pocket-pc/) among the attachment formats Pocket PCs could open. Whether that format is INKF, and whether ActiveSync produced it, remains unverified.

## Usage

Run from the project directory with uv. The default output uses RGB colors.

```sh
uv run inkf-decode examples/in/Planet.ink planet.svg
uv run inkf-decode --monochrome examples/in/Planet.ink planet-black.svg
```

The output path is optional. The decoder defaults to the input path with an `.svg` suffix. Once installed, the package also supports `python -m inkf_decoder`.

Use `--color-order bgr` to compare channel order. In Python, `parse()` returns an `rgb` tuple for each stroke. Pass `color_order=None` to `to_svg()` for monochrome output.

```python
from inkf_decoder import parse, to_svg

drawing = parse("examples/in/Planet.ink")
to_svg(drawing, "planet.svg")
```

## Sample verification

We inferred the layout from two samples. The repository includes Planet and its RGB reconstruction. In each file the declared payload ends at EOF, the first stroke begins at offset 32, and every decoded stroke contains a whole number of coordinate pairs.

| Input | Reconstructed SVG | File bytes | Payload bytes | Decoded strokes | Single-point strokes |
|---|---|---:|---:|---:|---:|
| AuguriNatale.ink | — | 6,758 | 6,726 | 186 | 8 |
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
| 2–4 | Stroke color | Red, green and blue, one unsigned byte each |
| 5–6 | Initial x | Unsigned 16-bit big-endian |
| 7–8 | Initial y | Unsigned 16-bit big-endian |
| 9 onward | Coordinate pairs | Signed 8-bit x and y increments, relative to the preceding point |

For example, `7f 02 00 ff 00 00 4f 00 85 f9 06` starts a green stroke at (79, 133). The first delta, `f9 06`, adds (−7, 6), giving (72, 139). A nine-byte stroke contains only its initial point.

## Stroke colors

Reading the three bytes after `7f 02` as RGB gives Planet blue oceans, green land and yellow stars. Reversing the channels gives red oceans and cyan stars. The table counts strokes, including isolated points.

| RGB | Color | Planet | AuguriNatale |
|---|---|---:|---:|
| `#000000` | Black | 15 | 21 |
| `#0000ff` | Blue | 38 | 141 |
| `#00ff00` | Green | 9 | 17 |
| `#00ffff` | Cyan | 43 | 3 |
| `#800000` | Maroon | 0 | 4 |
| `#808080` | Gray | 3 | 0 |
| `#ffff00` | Yellow | 12 | 0 |

The color renderer uses a fixed width of two SVG units, round caps and joins, and a radius of two units for isolated points. The original pen width is unknown. Monochrome mode preserves the earlier renderer’s width heuristic.

## Finding stroke boundaries

The decoder scans for `7f 02` with at least nine bytes remaining and a blue channel of `00`, `80` or `ff` at offset 4. Each stroke ends at the next accepted header or the end of the payload.

This rule is empirical. A matching sequence inside coordinate data could split a stroke. An unfamiliar blue value could cause the decoder to miss a boundary. The parser skips records shorter than nine bytes and ignores an unpaired final byte.
