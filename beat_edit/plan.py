"""Plano de cortes: transforma a grade de batidas em segmentos de vídeo."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Segment:
    index: int
    clip: str
    start: float   # início no vídeo final (s)
    end: float     # fim no vídeo final (s)
    clip_start: float  # onde começar dentro do clip fonte (s)

    @property
    def duration(self) -> float:
        return self.end - self.start

    def to_dict(self) -> dict:
        return {
            "index": self.index,
            "clip": self.clip,
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "duration": round(self.duration, 3),
            "clip_start": round(self.clip_start, 3),
        }


def make_plan(beats: list[float], duration: float, clips: list[str],
              beats_per_cut: int = 1, min_segment: float = 0.2) -> list[Segment]:
    """Um segmento a cada `beats_per_cut` batidas, clips em rodízio.

    Cortes só acontecem em batidas; segmentos curtos demais são fundidos
    com o próximo. O primeiro segmento começa em 0 e o último termina no
    fim do áudio.
    """
    if not clips:
        raise ValueError("informe pelo menos um clip")
    if beats_per_cut < 1:
        raise ValueError("beats_per_cut deve ser >= 1")
    cut_points = [0.0]
    for i, beat in enumerate(beats):
        if (i + 1) % beats_per_cut == 0 and beat - cut_points[-1] >= min_segment:
            cut_points.append(beat)
    if duration - cut_points[-1] < min_segment and len(cut_points) > 1:
        cut_points.pop()
    cut_points.append(duration)

    segments = []
    for i, (start, end) in enumerate(zip(cut_points, cut_points[1:])):
        segments.append(Segment(index=i, clip=clips[i % len(clips)],
                                start=start, end=end, clip_start=0.0))
    return segments


def plan_to_dict(bpm: float, duration: float, segments: list[Segment]) -> dict:
    return {
        "bpm": round(bpm, 2),
        "duration": round(duration, 3),
        "segments": [s.to_dict() for s in segments],
    }
