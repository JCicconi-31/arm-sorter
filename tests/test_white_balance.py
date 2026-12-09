"""Test del bilanciamento del bianco su immagini sintetiche."""

import numpy as np
import pytest

from arm_sorter.vision import apply_channel_gains


def test_apply_channel_gains_balances_dull_yellow():
    img = np.full((10, 10, 3), (100, 130, 140), dtype=np.uint8)
    mean_gray = (100 + 130 + 140) / 3.0
    gains = (mean_gray / 100.0, mean_gray / 130.0, mean_gray / 140.0)

    balanced = apply_channel_gains(img, gains)

    assert balanced.dtype == np.uint8
    assert balanced.shape == (10, 10, 3)
    b, g, r = balanced[0, 0]
    assert max(int(b), int(g), int(r)) - min(int(b), int(g), int(r)) <= 1
    assert abs(int(b) - round(mean_gray)) <= 1


def test_apply_channel_gains_clips_overflow_to_255():
    img = np.full((2, 2, 3), (250, 100, 50), dtype=np.uint8)

    result = apply_channel_gains(img, (1.2, 1.0, 1.0))

    assert result.dtype == np.uint8
    assert tuple(result[0, 0]) == (255, 100, 50)
    # verifica che l'immagine originale non venga modificata
    assert tuple(img[0, 0]) == (250, 100, 50)


def test_apply_channel_gains_rejects_wrong_shape():
    img = np.zeros((4, 4, 3), dtype=np.uint8)
    with pytest.raises(ValueError):
        apply_channel_gains(img, (1.0, 1.0))
