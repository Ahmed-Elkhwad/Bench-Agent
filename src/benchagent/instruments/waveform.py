"""Shared bounded waveform representation for tools and fault dictionaries."""

from bisect import bisect_right
from collections.abc import Sequence


def resample(points: Sequence[tuple[float, float]], t_stop: float) -> list[list[float]]:
    """Linearly interpolate to 21 samples and round both axes to four figures."""
    if not points or points[0][0] > 0 or points[-1][0] < t_stop:
        raise ValueError("Waveform must cover 0 through t_stop")
    times = [t for t, _ in points]
    samples = []
    for index in range(21):
        t = t_stop * index / 20
        right = min(max(1, bisect_right(times, t)), len(points) - 1)
        left_t, left_v = points[right - 1]
        right_t, right_v = points[right]
        value = left_v + (right_v - left_v) * (t - left_t) / (right_t - left_t)
        samples.append([float(f"{t:.4g}"), float(f"{value:.4g}")])
    return samples
