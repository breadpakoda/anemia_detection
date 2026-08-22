"""Crop the lower-eye region used as the conjunctiva screening input."""

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image, ImageOps


@dataclass(frozen=True)
class ConjunctivaCrop:
    image: Image.Image
    box: tuple[int, int, int, int]
    method: str


EYE_DETECTORS = tuple(
    cv2.CascadeClassifier(cv2.data.haarcascades + filename)
    for filename in ("haarcascade_eye.xml", "haarcascade_eye_tree_eyeglasses.xml")
)


def _bounded_box(left: int, top: int, right: int, bottom: int, width: int, height: int):
    left = max(0, min(left, width - 1))
    top = max(0, min(top, height - 1))
    right = max(left + 1, min(right, width))
    bottom = max(top + 1, min(bottom, height))
    return left, top, right, bottom


def _detected_eye_box(image: Image.Image):
    pixels = np.asarray(image.convert("RGB"))
    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    variants = (gray, cv2.equalizeHist(gray))
    candidates = []
    for variant in variants:
        for detector in EYE_DETECTORS:
            detected = detector.detectMultiScale(
                variant, scaleFactor=1.08, minNeighbors=3, minSize=(24, 24)
            )
            candidates.extend(detected)
    if not candidates:
        return None
    return max(candidates, key=lambda candidate: candidate[2] * candidate[3])


def has_detectable_eye(image: Image.Image) -> bool:
    """Return whether the image contains an eye detectable by OpenCV."""
    oriented = ImageOps.exif_transpose(image).convert("RGB")
    return _detected_eye_box(oriented) is not None


def extract_pink_conjunctiva(image: Image.Image) -> ConjunctivaCrop:
    """Apply the tested pink/red ROI extraction to an uploaded eye image."""
    oriented = ImageOps.exif_transpose(image).convert("RGB")
    bgr = cv2.cvtColor(np.asarray(oriented), cv2.COLOR_RGB2BGR)
    height, width = bgr.shape[:2]
    gray = cv2.equalizeHist(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY))
    eyes = EYE_DETECTORS[0].detectMultiScale(
        gray, scaleFactor=1.08, minNeighbors=3, minSize=(24, 24)
    )
    if len(eyes):
        eye_x, eye_y, eye_width, eye_height = max(
        eyes, key=lambda box: box[2] * box[3]
        )
        left = max(0, int(eye_x - eye_width * 0.45))
        top = max(0, int(eye_y - eye_height * 0.25))
        right = min(width, int(eye_x + eye_width * 1.45))
        bottom = min(height, int(eye_y + eye_height * 2.1))
    else:
        left, right = int(width * 0.08), int(width * 0.92)
        top, bottom = int(height * 0.15), int(height * 0.95)

    eye_region = bgr[top:bottom, left:right]
    hsv = cv2.cvtColor(eye_region, cv2.COLOR_BGR2HSV)
    blue, green, red = cv2.split(eye_region)
    pink_hue = cv2.inRange(hsv, np.array([0, 8, 35]), np.array([35, 255, 255]))
    pink_hue |= cv2.inRange(hsv, np.array([140, 8, 35]), np.array([179, 255, 255]))
    red_score = red.astype(np.int16) - (green.astype(np.int16) + blue.astype(np.int16)) // 2
    lower_half = red_score[int(red_score.shape[0] * 0.35):]
    adaptive_threshold = max(1, int(np.percentile(lower_half, 72)))
    red_dominant = (red_score >= adaptive_threshold).astype(np.uint8) * 255
    mask = cv2.bitwise_and(pink_hue, red_dominant)
    mask[: int(mask.shape[0] * 0.35), :] = 0
    kernel = np.ones((7, 7), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    region_height, region_width = mask.shape
    candidates = [
        contour for contour in contours
        if cv2.contourArea(contour) >= max(20, region_width * region_height * 0.002)
    ]
    if candidates:
        x, y, crop_width, crop_height = cv2.boundingRect(max(candidates, key=cv2.contourArea))
        pad_x, pad_y = max(8, int(crop_width * 0.35)), max(8, int(crop_height * 0.35))
        crop_left, crop_top = max(0, x - pad_x), max(0, y - pad_y)
        crop_right = min(region_width, x + crop_width + pad_x)
        crop_bottom = min(region_height, y + crop_height + pad_y)
    else:
        crop_left, crop_top, crop_right, crop_bottom = 0, int(region_height * 0.52), region_width, region_height
    box = (left + crop_left, top + crop_top, left + crop_right, top + crop_bottom)
    crop = bgr[box[1]:box[3], box[0]:box[2]]
    return ConjunctivaCrop(
        Image.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB)), box, "pink/red conjunctiva extractor"
    )


def crop_conjunctiva(image: Image.Image) -> ConjunctivaCrop:
    """Return a consistent lower-eye crop for a close-up eye photograph.

    The capture screen asks the user to fill the frame with one eye. In that
    constrained input, the lower half contains the exposed lower conjunctiva.
    EXIF orientation is applied before coordinates are calculated so phone
    portrait photos are handled consistently.
    """
    oriented = ImageOps.exif_transpose(image).convert("RGB")
    width, height = oriented.size
    detected = _detected_eye_box(oriented)
    if detected is not None:
        eye_left, eye_top, eye_width, eye_height = detected
        center_x = eye_left + eye_width / 2
        center_y = eye_top + eye_height * 0.58
        crop_width = eye_width * 1.7
        crop_height = eye_height * 2.0
        box = _bounded_box(
            round(center_x - crop_width / 2),
            round(center_y - crop_height / 2),
            round(center_x + crop_width / 2),
            round(center_y + crop_height / 2),
            width,
            height,
        )
        return ConjunctivaCrop(oriented.crop(box), box, "eye detector")

    left = round(width * 0.08)
    right = round(width * 0.92)
    top = round(height * 0.34)
    bottom = round(height * 0.90)
    box = _bounded_box(left, top, right, bottom, width, height)
    return ConjunctivaCrop(oriented.crop(box), box, "close-up fallback")
