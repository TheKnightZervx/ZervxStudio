"""Transcript data shared by subtitles, highlights, Shorts and the content assistant."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Word:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class Segment:
    start: float
    end: float
    text: str
    words: tuple[Word, ...] = ()


def remap(segments, keep) -> list[Segment]:
    """Move timings onto a timeline made of the (start, end) source ranges in `keep`."""
    result, offset = [], 0.0
    for begin, finish in keep:
        for segment in segments:
            if segment.words:
                words = tuple(
                    Word(max(w.start, begin) - begin + offset,
                         min(w.end, finish) - begin + offset, w.text)
                    for w in segment.words if begin <= (w.start + w.end) / 2 < finish)
                if words:
                    result.append(Segment(words[0].start, words[-1].end,
                                          " ".join(w.text for w in words), words))
            elif min(segment.end, finish) - max(segment.start, begin) > 0.1:
                result.append(Segment(max(segment.start, begin) - begin + offset,
                                      min(segment.end, finish) - begin + offset, segment.text))
        offset += finish - begin
    return result
