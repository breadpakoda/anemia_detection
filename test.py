"""Experiment with extracting the pink/red conjunctiva region from an eye photo.

Run:
	python test.py "path/to/eye-photo.jpg"
"""

import argparse
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np


EYE_CASCADE = cv2.CascadeClassifier(
	cv2.data.haarcascades + "haarcascade_eye.xml"
)


def find_eye_region(image: np.ndarray) -> tuple[np.ndarray, tuple[int, int, int, int]]:
	"""Find an eye, or use the central image when the cascade misses it."""
	height, width = image.shape[:2]
	gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
	gray = cv2.equalizeHist(gray)
	eyes = EYE_CASCADE.detectMultiScale(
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
		return image[top:bottom, left:right], (left, top, right, bottom)

	left, right = int(width * 0.08), int(width * 0.92)
	top, bottom = int(height * 0.15), int(height * 0.95)
	return image[top:bottom, left:right], (left, top, right, bottom)


def crop_pink_region(eye_region: np.ndarray) -> tuple[np.ndarray, np.ndarray, tuple[int, int, int, int]]:
	"""Return the strongest pink/red region, its mask, and its crop box."""
	hsv = cv2.cvtColor(eye_region, cv2.COLOR_BGR2HSV)
	blue, green, red = cv2.split(eye_region)

	pink_hue = cv2.inRange(hsv, np.array([0, 8, 35]), np.array([35, 255, 255]))
	pink_hue |= cv2.inRange(hsv, np.array([140, 8, 35]), np.array([179, 255, 255]))
	red_score = red.astype(np.int16) - (
		green.astype(np.int16) + blue.astype(np.int16)
	) // 2
	# Use the strongest red pixels in this ROI instead of an absolute skin-tone threshold.
	lower_half = red_score[int(red_score.shape[0] * 0.35):]
	adaptive_threshold = max(1, int(np.percentile(lower_half, 72)))
	red_dominant = (red_score >= adaptive_threshold).astype(np.uint8) * 255
	mask = cv2.bitwise_and(pink_hue, red_dominant)
	# The exposed conjunctiva is below the eye opening; ignore eyebrow and upper-skin color.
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

	if not candidates:
		top = int(region_height * 0.52)
		return eye_region[top:, :], mask, (0, top, region_width, region_height)

	best = max(candidates, key=cv2.contourArea)
	x, y, width, height = cv2.boundingRect(best)
	pad_x, pad_y = max(8, int(width * 0.35)), max(8, int(height * 0.35))
	left, top = max(0, x - pad_x), max(0, y - pad_y)
	right = min(region_width, x + width + pad_x)
	bottom = min(region_height, y + height + pad_y)
	return eye_region[top:bottom, left:right], mask, (left, top, right, bottom)


def main() -> None:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument(
		"image_path",
		type=Path,
		nargs="?",
		help="Path to the eye image; paste it when prompted if omitted",
	)
	args = parser.parse_args()
	image_path = args.image_path or Path(input("Enter the image path: ").strip().strip('"'))

	image = cv2.imread(str(image_path))
	if image is None:
		raise SystemExit(f"Could not read image: {image_path}")

	eye_region, eye_box = find_eye_region(image)
	crop, mask, crop_box = crop_pink_region(eye_region)
	original_colors = cv2.bitwise_and(eye_region, eye_region, mask=mask)

	display = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
	left, top, right, bottom = eye_box
	cv2.rectangle(display, (left, top), (right, bottom), (255, 190, 0), 3)
	crop_left, crop_top, crop_right, crop_bottom = crop_box
	cv2.rectangle(
		display,
		(left + crop_left, top + crop_top),
		(left + crop_right, top + crop_bottom),
		(255, 0, 0),
		3,
	)

	figure, axes = plt.subplots(1, 4, figsize=(18, 5))
	axes[0].imshow(display)
	axes[0].set_title("Original: yellow eye ROI, red crop")
	axes[1].imshow(mask, cmap="gray")
	axes[1].set_title("Pink/red mask")
	axes[2].imshow(cv2.cvtColor(original_colors, cv2.COLOR_BGR2RGB))
	axes[2].set_title("Original colors in mask")
	axes[3].imshow(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
	axes[3].set_title("Extracted conjunctiva")
	for axis in axes:
		axis.axis("off")
	figure.tight_layout()
	plt.show()


if __name__ == "__main__":
	main()
