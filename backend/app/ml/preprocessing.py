"""Deterministic face quality evaluation and approximate bbox-to-ArcFace preprocessing.

IMPORTANT:
- The supplied YOLOv8 model (`yolov8n_100e.pt`) outputs bounding boxes only (no 5-point landmarks).
- Therefore, this module uses deterministic square-padded bounding-box cropping followed by
  aspect-ratio-preserving neutral padding & resize to 112x112 RGB normalized to [-1, 1].
- This is approximate preprocessing, NOT five-point facial landmark alignment.
- Exact same pipeline is used across reference enrollment, student selfies, and classroom crops,
  versioned via PREPROCESSING_VERSION.
"""

from dataclasses import dataclass, field
from typing import Tuple

import cv2
import numpy as np

PREPROCESSING_VERSION = "yolo_bbox_square_pad_v1"


class VisionInferenceError(RuntimeError):
    """Raised when image decoding or local CPU model inference fails."""


@dataclass(frozen=True)
class FaceQualityResult:
    """Quality telemetry and pass/fail reasons for an extracted face bounding box."""

    usable: bool
    confidence: float
    box_width: float
    box_height: float
    blur_laplacian: float
    brightness_mean: float
    clipped_ratio: float
    reasons: list[str] = field(default_factory=list)


def decode_image_bytes(raw_bytes: bytes) -> np.ndarray:
    """Decode uploaded JPEG/PNG bytes into a BGR uint8 OpenCV image."""
    if not raw_bytes:
        raise VisionInferenceError("Empty image payload received.")
    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    image_bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if image_bgr is None or image_bgr.size == 0:
        raise VisionInferenceError("Uploaded file could not be decoded as a valid image.")
    return image_bgr


def enhance_image_for_blur_recovery(image_bgr: np.ndarray) -> np.ndarray:
    """
    Apply deterministic mild unsharp-mask sharpening and local contrast normalization (CLAHE)
    on a copy of a slightly blurry or dim classroom photograph to recover missed faces.
    """
    lab = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
    l_enhanced = clahe.apply(l_ch)
    contrast_bgr = cv2.cvtColor(cv2.merge((l_enhanced, a_ch, b_ch)), cv2.COLOR_LAB2BGR)
    blurred = cv2.GaussianBlur(contrast_bgr, (0, 0), sigmaX=1.2)
    sharpened = cv2.addWeighted(contrast_bgr, 1.45, blurred, -0.45, 0)
    return sharpened


def _compute_square_crop_coords(
    img_w: int,
    img_h: int,
    bbox_xyxy: Tuple[float, float, float, float],
    padding_ratio: float = 0.15,
) -> tuple[int, int, int]:
    """Return integer square crop bounds (x_center, y_center, side_px) around a YOLO bbox."""
    x1, y1, x2, y2 = bbox_xyxy
    w = max(1.0, x2 - x1)
    h = max(1.0, y2 - y1)
    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0
    side = int(round(max(w, h) * (1.0 + 2.0 * padding_ratio)))
    side = max(side, 8)
    return int(round(cx)), int(round(cy)), side


def extract_square_padded_crop(
    image_bgr: np.ndarray,
    bbox_xyxy: Tuple[float, float, float, float],
    padding_ratio: float = 0.15,
) -> np.ndarray:
    """
    Expand the YOLO bbox into a square crop centered on the face, using symmetric neutral
    padding (128, 128, 128) where the square extends past image borders so aspect ratio
    is always preserved 1:1 before resizing to 112x112.
    """
    img_h, img_w = image_bgr.shape[:2]
    cx, cy, side = _compute_square_crop_coords(img_w, img_h, bbox_xyxy, padding_ratio=padding_ratio)

    half = side // 2
    sx1 = cx - half
    sy1 = cy - half
    sx2 = sx1 + side
    sy2 = sy1 + side

    canvas = np.full((side, side, 3), 128, dtype=np.uint8)

    src_x1 = max(0, sx1)
    src_y1 = max(0, sy1)
    src_x2 = min(img_w, sx2)
    src_y2 = min(img_h, sy2)

    if src_x2 <= src_x1 or src_y2 <= src_y1:
        return canvas

    dst_x1 = src_x1 - sx1
    dst_y1 = src_y1 - sy1
    dst_x2 = dst_x1 + (src_x2 - src_x1)
    dst_y2 = dst_y1 + (src_y2 - src_y1)

    canvas[dst_y1:dst_y2, dst_x1:dst_x2] = image_bgr[src_y1:src_y2, src_x1:src_x2]
    return canvas


def evaluate_face_crop_quality(
    image_bgr: np.ndarray,
    bbox_xyxy: Tuple[float, float, float, float],
    *,
    confidence: float,
    min_confidence: float,
    min_size_px: int,
    min_blur_laplacian: float,
    min_brightness: float,
    max_brightness: float,
    max_clipped_ratio: float = 0.25,
) -> FaceQualityResult:
    """Assess whether a detected face box is sharp, unclipped, well-lit, and large enough."""
    img_h, img_w = image_bgr.shape[:2]
    x1, y1, x2, y2 = bbox_xyxy
    raw_w = max(0.0, x2 - x1)
    raw_h = max(0.0, y2 - y1)

    reasons: list[str] = []

    if confidence < min_confidence:
        reasons.append(f"Low face detection confidence ({confidence:.2f} < {min_confidence:.2f}).")

    short_side = min(raw_w, raw_h)
    if short_side < min_size_px:
        reasons.append(f"Detected face is too small ({int(round(short_side))}px < {min_size_px}px).")

    # Aspect ratio check (reject extreme distortions or partial edge slivers)
    aspect = (raw_w / raw_h) if raw_h > 0 else 0.0
    if aspect < 0.40 or aspect > 2.20:
        reasons.append(f"Ambiguous face aspect ratio ({aspect:.2f}).")

    # Clipped face check: measure how much of the padded square crop falls outside image borders
    cx, cy, side = _compute_square_crop_coords(img_w, img_h, bbox_xyxy, padding_ratio=0.05)
    half = side // 2
    sx1, sy1, sx2, sy2 = cx - half, cy - half, cx - half + side, cy - half + side
    in_w = max(0, min(img_w, sx2) - max(0, sx1))
    in_h = max(0, min(img_h, sy2) - max(0, sy1))
    inside_area = in_w * in_h
    total_area = max(1, side * side)
    clipped_ratio = max(0.0, 1.0 - (inside_area / total_area))
    if clipped_ratio > max_clipped_ratio:
        reasons.append(f"Face appears cropped or clipped near image border ({clipped_ratio:.0%} out of bounds).")

    # Compute blur & brightness strictly inside the raw tight face crop resized to 112x112
    ix1, iy1 = max(0, int(round(x1))), max(0, int(round(y1)))
    ix2, iy2 = min(img_w, int(round(x2))), min(img_h, int(round(y2)))
    if ix2 - ix1 < 8 or iy2 - iy1 < 8:
        blur_laplacian = 0.0
        brightness_mean = 0.0
        reasons.append("Face region is too narrow to inspect focus/lighting.")
    else:
        tight_crop = image_bgr[iy1:iy2, ix1:ix2]
        gray = cv2.cvtColor(tight_crop, cv2.COLOR_BGR2GRAY)
        gray_112 = cv2.resize(gray, (112, 112), interpolation=cv2.INTER_AREA)
        blur_laplacian = float(cv2.Laplacian(gray_112, cv2.CV_64F).var())
        brightness_mean = float(np.mean(gray_112))

        if blur_laplacian < min_blur_laplacian:
            reasons.append(
                f"Face appears blurry (Laplacian variance {blur_laplacian:.1f} < {min_blur_laplacian:.1f})."
            )
        if brightness_mean < min_brightness:
            reasons.append(f"Face is underexposed / too dark (mean luminance {brightness_mean:.1f}).")
        elif brightness_mean > max_brightness:
            reasons.append(f"Face is overexposed / washed out (mean luminance {brightness_mean:.1f}).")

    return FaceQualityResult(
        usable=len(reasons) == 0,
        confidence=float(confidence),
        box_width=float(raw_w),
        box_height=float(raw_h),
        blur_laplacian=round(blur_laplacian, 2),
        brightness_mean=round(brightness_mean, 2),
        clipped_ratio=round(clipped_ratio, 3),
        reasons=reasons,
    )


def preprocess_face_bbox_for_arcface(
    image_bgr: np.ndarray,
    bbox_xyxy: Tuple[float, float, float, float],
    padding_ratio: float = 0.15,
) -> np.ndarray:
    """
    Preprocess a detected face bounding box for ArcFace w600k_r50.onnx:
      1. Square-padded crop (aspect-ratio preserving).
      2. Resize to 112 x 112.
      3. Convert BGR -> RGB.
      4. Normalize via (pixel - 127.5) / 127.5 into float32 [-1, 1].
      5. Convert HWC -> NCHW (1, 3, 112, 112).
    """
    square_crop = extract_square_padded_crop(image_bgr, bbox_xyxy, padding_ratio=padding_ratio)
    interp = cv2.INTER_AREA if square_crop.shape[0] >= 112 else cv2.INTER_CUBIC
    resized_bgr = cv2.resize(square_crop, (112, 112), interpolation=interp)
    rgb = cv2.cvtColor(resized_bgr, cv2.COLOR_BGR2RGB).astype(np.float32)
    normalized = (rgb - 127.5) / 127.5
    nchw = np.transpose(normalized, (2, 0, 1))[np.newaxis, ...]
    return np.ascontiguousarray(nchw, dtype=np.float32)
