"""Análise de áudio: detecção de BPM e grade de batidas.

Sem dependências pesadas: o áudio é decodificado pelo ffmpeg para PCM
mono e a análise (envelope de onset + autocorrelação) é feita só com a
biblioteca padrão do Python.
"""

from __future__ import annotations

import array
import math
import shutil
import subprocess
from dataclasses import dataclass

SAMPLE_RATE = 22050
HOP = 512  # amostras por quadro do envelope (~23 ms)


@dataclass
class BeatGrid:
    bpm: float
    beats: list[float]  # tempos das batidas, em segundos
    duration: float

    def to_dict(self) -> dict:
        return {
            "bpm": round(self.bpm, 2),
            "duration": round(self.duration, 3),
            "beats": [round(b, 3) for b in self.beats],
        }


def decode_audio(path: str) -> array.array:
    """Decodifica qualquer áudio/vídeo para PCM float32 mono via ffmpeg."""
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg não encontrado no PATH")
    cmd = [
        "ffmpeg", "-v", "error", "-i", path,
        "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE),
        "-f", "f32le", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg falhou ao decodificar {path}: "
                           f"{proc.stderr.decode(errors='replace')[:300]}")
    samples = array.array("f")
    samples.frombytes(proc.stdout)
    if not samples:
        raise ValueError(f"nenhum áudio decodificado de {path}")
    return samples


def onset_envelope(samples: array.array) -> list[float]:
    """Envelope de onset: aumento de energia quadro a quadro."""
    frames = len(samples) // HOP
    energies = []
    for i in range(frames):
        chunk = samples[i * HOP:(i + 1) * HOP]
        energies.append(math.sqrt(sum(s * s for s in chunk) / HOP))
    envelope = [0.0]
    for prev, cur in zip(energies, energies[1:]):
        envelope.append(max(0.0, cur - prev))
    return envelope


def estimate_bpm(envelope: list[float], min_bpm: float = 60.0,
                 max_bpm: float = 180.0) -> float:
    """Estima o BPM por autocorrelação do envelope de onset."""
    fps = SAMPLE_RATE / HOP
    mean = sum(envelope) / len(envelope)
    centered = [v - mean for v in envelope]

    def shifted(i: int, lag: float) -> float:
        pos = i + lag
        lo = int(pos)
        if lo + 1 >= len(centered):
            return 0.0
        frac = pos - lo
        return centered[lo] * (1 - frac) + centered[lo + 1] * frac

    # Lag fracionário: o período raramente é um número inteiro de quadros
    # (120 BPM = 21,5 quadros) e, com lag inteiro, o dobro do período
    # alinharia melhor e o BPM sairia pela metade.
    scores: dict[float, float] = {}
    bpm = min_bpm
    while bpm <= max_bpm:
        lag = fps * 60.0 / bpm
        n = len(centered) - int(lag) - 1
        score = sum(centered[i] * shifted(i, lag) for i in range(n)) / n
        score *= 1.0 - 0.3 * abs(math.log2(bpm / 120.0))
        scores[bpm] = score
        bpm += 0.5
    best_bpm = max(scores, key=scores.get)
    # Correção de oitava: se o dobro do BPM pontua quase igual, ele é o
    # tempo real (ex.: 156 BPM detectado como 78).
    while best_bpm * 2 <= max_bpm:
        near_double = max((s for b, s in scores.items()
                           if abs(b - best_bpm * 2) <= 1.0), default=0.0)
        if near_double < 0.7 * scores[best_bpm]:
            break
        best_bpm = max((b for b in scores if abs(b - best_bpm * 2) <= 1.0),
                       key=scores.get)
    return best_bpm


def beat_grid(envelope: list[float], bpm: float, duration: float) -> list[float]:
    """Posiciona a grade de batidas na fase com mais onsets."""
    fps = SAMPLE_RATE / HOP
    period = 60.0 / bpm
    best_offset, best_score = 0.0, float("-inf")
    steps = 100
    for i in range(steps):
        offset = period * i / steps
        score, t = 0.0, offset
        while t < duration:
            idx = int(t * fps)
            if idx < len(envelope):
                score += envelope[idx]
            t += period
        if score > best_score:
            best_offset, best_score = offset, score
    beats, t = [], best_offset
    while t < duration:
        beats.append(round(t, 3))
        t += period
    return beats


def analyze(path: str) -> BeatGrid:
    samples = decode_audio(path)
    duration = len(samples) / SAMPLE_RATE
    envelope = onset_envelope(samples)
    bpm = estimate_bpm(envelope)
    return BeatGrid(bpm=bpm, beats=beat_grid(envelope, bpm, duration),
                    duration=duration)
