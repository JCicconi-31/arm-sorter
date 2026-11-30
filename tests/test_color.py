"""Test della pipeline colore su immagini sintetiche (niente webcam)."""

import cv2
import numpy as np
import pytest

from arm_sorter.vision import find_object, largest_blob, HSVRange, ColorDetector

YELLOW_BGR = (0, 255, 255) 
YELLOW = HSVRange(20, 35, 100, 255, 100, 255)
RED = HSVRange(170, 10, 100, 255, 100, 255)


def blank(h=240, w=320):
    return np.zeros((h, w, 3), np.uint8)


def test_finds_centroid_of_yellow_square():
    img = blank()
    cv2.rectangle(img, (100, 50), (160, 110), YELLOW_BGR, -1)  # centro (130, 80)
    blob, mask, _ = find_object(img, YELLOW)
    assert blob is not None
    assert abs(blob.cx - 130) <= 1 and abs(blob.cy - 80) <= 1
    assert mask.dtype == np.uint8 and mask.shape == img.shape[:2]


def test_ignores_other_colors():
    img = blank()
    cv2.rectangle(img, (100, 50), (160, 110), (255, 0, 0), -1)  # blu
    blob, _, _ = find_object(img, YELLOW)
    assert blob is None


def test_picks_largest_of_two():
    img = blank()
    cv2.rectangle(img, (10, 10), (40, 40), YELLOW_BGR, -1)     # piccolo
    cv2.rectangle(img, (150, 100), (250, 200), YELLOW_BGR, -1)  # grande, centro (200, 150)
    blob, _, _ = find_object(img, YELLOW)
    assert blob is not None
    assert abs(blob.cx - 200) <= 1 and abs(blob.cy - 150) <= 1


def test_small_blob_is_treated_as_noise():
    mask = np.zeros((100, 100), np.uint8)
    cv2.rectangle(mask, (10, 10), (25, 25), 255, -1)  # ~225 px < 500
    assert largest_blob(mask) is None
    assert largest_blob(mask, min_area=100) is not None


def test_empty_mask_returns_none():
    assert largest_blob(np.zeros((50, 50), np.uint8)) is None


def test_red_near_max_H():
    img = blank()
    cv2.rectangle(img, (100, 50), (160, 110), (178, 255, 255), -1)  
    img_bgr = cv2.cvtColor(img, cv2.COLOR_HSV2BGR)
    blob, mask, _ = find_object(img_bgr, RED)
    assert blob is not None
    assert abs(blob.cx - 130) <= 1 and abs(blob.cy - 80) <= 1
    assert mask.dtype == np.uint8 and mask.shape == img_bgr.shape[:2]


def test_red_near_0():
    img = blank()
    cv2.rectangle(img, (100, 50), (160, 110), (3, 255, 255), -1)  
    img_bgr = cv2.cvtColor(img, cv2.COLOR_HSV2BGR)
    blob, mask, _ = find_object(img_bgr, RED)
    assert blob is not None
    assert abs(blob.cx - 130) <= 1 and abs(blob.cy - 80) <= 1
    assert mask.dtype == np.uint8 and mask.shape == img_bgr.shape[:2]


def test_red_expect_rest():
    img = blank()
    cv2.rectangle(img, (100, 50), (160, 110), (60, 255, 255), -1)  
    img_bgr = cv2.cvtColor(img, cv2.COLOR_HSV2BGR)
    blob, mask, _ = find_object(img_bgr, RED)
    assert blob is None
    assert mask.dtype == np.uint8 and mask.shape == img_bgr.shape[:2]


def test_interval_not_valid_saturation():
    with pytest.raises(ValueError):
        WRONGSATURATION = HSVRange(20, 35, 200, 100, 100, 255)


def test_interval_not_valid_hue():
    with pytest.raises(ValueError):
        WRONGHUE = HSVRange(200, 214, 100, 255, 100, 255)
    

def test_color_detector():  
    color_detector = ColorDetector(YELLOW)
    img = blank()
    cv2.rectangle(img, (100, 50), (160, 110), YELLOW_BGR, -1)  # centro (130, 80)
    blob = color_detector.detect(img)
    assert blob is not None
    assert abs(blob.cx - 130) <= 1 and abs(blob.cy - 80) <= 1