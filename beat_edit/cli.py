"""Interface de linha de comando do beat-edit."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .audio import analyze
from .plan import make_plan, plan_to_dict
from .render import render


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="beat-edit",
        description="Edits verticais sincronizadas na batida da música.")
    parser.add_argument("--version", action="version",
                        version=f"beat-edit {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("analyze", help="detecta BPM e batidas de um áudio")
    p.add_argument("audio")
    p.add_argument("-o", "--output", help="salvar o JSON neste arquivo")

    p = sub.add_parser("plan", help="gera o plano de cortes em JSON")
    p.add_argument("audio")
    p.add_argument("clips", nargs="+", help="clips de vídeo em rodízio")
    p.add_argument("--beats-per-cut", type=int, default=1,
                   help="batidas por corte (padrão: 1)")
    p.add_argument("-o", "--output", help="salvar o JSON neste arquivo")

    p = sub.add_parser("render", help="monta o vídeo final 1080x1920")
    p.add_argument("audio")
    p.add_argument("clips", nargs="+", help="clips de vídeo em rodízio")
    p.add_argument("--beats-per-cut", type=int, default=1,
                   help="batidas por corte (padrão: 1)")
    p.add_argument("-o", "--output", default="edit.mp4",
                   help="arquivo de saída (padrão: edit.mp4)")
    return parser


def _emit(data: dict, output: str | None) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False)
    if output:
        with open(output, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
        print(f"salvo em {output}")
    else:
        print(text)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        grid = analyze(args.audio)
        if args.command == "analyze":
            _emit(grid.to_dict(), args.output)
        elif args.command == "plan":
            segments = make_plan(grid.beats, grid.duration, args.clips,
                                 beats_per_cut=args.beats_per_cut)
            _emit(plan_to_dict(grid.bpm, grid.duration, segments), args.output)
        elif args.command == "render":
            segments = make_plan(grid.beats, grid.duration, args.clips,
                                 beats_per_cut=args.beats_per_cut)
            render(segments, args.audio, args.output)
            print(f"{args.output}: {len(segments)} cortes em "
                  f"{grid.bpm:.1f} BPM, {grid.duration:.1f}s")
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
