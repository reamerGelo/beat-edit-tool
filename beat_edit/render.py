"""Renderização: monta o vídeo vertical cortando nos beats via ffmpeg.

Cada clip é recortado no centro (personagem no meio do enquadramento)
para 9:16 e redimensionado para 1080x1920. Os segmentos são
concatenados e o áudio original entra por cima, sem deslocamento.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile

from .plan import Segment

WIDTH, HEIGHT = 1080, 1920

# Crop central 9:16 (funciona para fonte horizontal ou vertical) + scale.
CENTER_CROP = (
    "crop='min(iw,ih*9/16)':'min(ih,iw*16/9)',"
    f"scale={WIDTH}:{HEIGHT}:flags=lanczos,setsar=1,fps=30"
)


def _run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"comando falhou: {' '.join(cmd[:6])}...\n"
                           f"{proc.stderr[-500:]}")


def render_segment(segment: Segment, out_path: str) -> None:
    """Renderiza um segmento mudo, já no enquadramento final."""
    _run([
        "ffmpeg", "-y", "-v", "error",
        "-ss", str(segment.clip_start), "-i", segment.clip,
        "-t", str(segment.duration),
        "-vf", CENTER_CROP, "-an",
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        out_path,
    ])


def render(segments: list[Segment], audio_path: str, out_path: str) -> str:
    """Monta o vídeo final: segmentos concatenados + áudio original."""
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg não encontrado no PATH")
    if not segments:
        raise ValueError("plano sem segmentos")
    duration = segments[-1].end
    with tempfile.TemporaryDirectory(prefix="beat-edit-") as tmp:
        parts = []
        for seg in segments:
            part = os.path.join(tmp, f"seg{seg.index:04d}.mp4")
            render_segment(seg, part)
            parts.append(part)
        listing = os.path.join(tmp, "lista.txt")
        with open(listing, "w", encoding="utf-8") as fh:
            for part in parts:
                fh.write(f"file '{part}'\n")
        _run([
            "ffmpeg", "-y", "-v", "error",
            "-f", "concat", "-safe", "0", "-i", listing,
            "-i", audio_path,
            "-map", "0:v", "-map", "1:a",
            "-t", str(duration),
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            out_path,
        ])
    return out_path
