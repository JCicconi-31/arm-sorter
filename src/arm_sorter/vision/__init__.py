"""Visione: trovare gli oggetti nell'immagine della webcam."""

from arm_sorter.vision.color import Blob, color_mask, find_object, largest_blob, to_hsv, HSVRange, ColorDetector
from arm_sorter.vision.white_balance import apply_channel_gains, compute_channel_gains

__all__ = [
    "Blob",
    "color_mask",
    "find_object",
    "largest_blob",
    "to_hsv",
    "HSVRange",
    "ColorDetector",
    "apply_channel_gains",
    "compute_channel_gains",
]
