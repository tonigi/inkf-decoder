from argparse import ArgumentParser
from pathlib import Path

from .decoder import dump_summary, parse, to_svg


def main():
    parser = ArgumentParser(description="Reconstruct an INKF drawing as SVG.")
    parser.add_argument("input", type=Path, help="input .ink file")
    parser.add_argument(
        "output",
        type=Path,
        nargs="?",
        help="output SVG file (defaults to the input path with an .svg suffix)",
    )
    colors = parser.add_mutually_exclusive_group()
    colors.add_argument(
        "--color-order", choices=("rgb", "bgr"), default="rgb",
        help="stroke channel order (default: rgb)",
    )
    colors.add_argument(
        "--monochrome", dest="color_order", action="store_const", const=None,
        help="reproduce the original black-ink rendering",
    )
    args = parser.parse_args()
    output = args.output if args.output is not None else args.input.with_suffix(".svg")
    parsed = parse(args.input)
    dump_summary(parsed)
    to_svg(parsed, output, color_order=args.color_order)
    print(output)


if __name__ == "__main__":
    main()
