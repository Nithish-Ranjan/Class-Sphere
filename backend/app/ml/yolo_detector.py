"""Isolated CPU YOLOv8 face detector loader using strictly the verified `yolov8n_100e.pt` asset."""

from dataclasses import dataclass
from functools import lru_cache
import math
import os
from pathlib import Path
from threading import Lock
from typing import Tuple

import numpy as np

from app.core.config import get_settings
from app.ml.preprocessing import VisionInferenceError

_YOLO_PREDICT_LOCK = Lock()


@dataclass(frozen=True)
class FaceDetection:
    """Single face detection returned by the local YOLO model."""

    bbox_xyxy: Tuple[float, float, float, float]
    confidence: float
    class_id: int
    class_name: str


def _ensure_ultralytics_config_dir() -> None:
    """Point Ultralytics settings to a writable workspace subfolder inside backend/.ultralytics."""
    backend_root = Path(__file__).resolve().parents[2]
    cfg_dir = backend_root / ".ultralytics"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("YOLO_CONFIG_DIR", str(cfg_dir))


@lru_cache(maxsize=1)
def _load_yolo_face_model():
    """Load and verify the permitted YOLOv8 face detection checkpoint on CPU."""
    _ensure_ultralytics_config_dir()
    settings = get_settings()
    model_path = settings.yolo_model_path

    if not model_path.exists():
        raise VisionInferenceError(
            f"Permitted YOLO face detection checkpoint not found at {model_path}."
        )
    if model_path.name != "yolov8n_100e.pt":
        raise VisionInferenceError(
            f"Unauthorized YOLO model filename '{model_path.name}'. Only 'yolov8n_100e.pt' is permitted."
        )

    from ultralytics import YOLO

    model = YOLO(str(model_path))
    if getattr(model, "task", None) != "detect":
        raise VisionInferenceError(
            f"YOLO checkpoint task mismatch: expected 'detect', got '{getattr(model, 'task', None)}'."
        )
    names = getattr(model, "names", {})
    if not isinstance(names, dict) or list(names.values()) != ["Face"]:
        raise VisionInferenceError(
            f"YOLO checkpoint class names mismatch: expected {{0: 'Face'}}, got {names!r}."
        )
    return model


def _predict_single_image(
    image_bgr: np.ndarray,
    *,
    conf_threshold: float,
    imgsz: int,
    iou: float = 0.50,
    max_det: int = 300,
) -> list[FaceDetection]:
    if image_bgr is None or image_bgr.size == 0:
        raise VisionInferenceError("Cannot run face detection on an empty image.")

    try:
        model = _load_yolo_face_model()
        with _YOLO_PREDICT_LOCK:
            results = model.predict(
                source=image_bgr,
                conf=conf_threshold,
                iou=iou,
                imgsz=imgsz,
                max_det=max_det,
                device="cpu",
                verbose=False,
            )
    except VisionInferenceError:
        raise
    except Exception as exc:
        raise VisionInferenceError(f"YOLO face detection inference failed: {exc}") from exc

    if not results:
        return []

    boxes = results[0].boxes
    if boxes is None or len(boxes) == 0:
        return []

    names = getattr(model, "names", {0: "Face"})
    xyxy_list = boxes.xyxy.tolist()
    conf_list = boxes.conf.tolist()
    cls_list = boxes.cls.tolist()

    detections: list[FaceDetection] = []
    for box, conf, cls_val in zip(xyxy_list, conf_list, cls_list):
        cls_id = int(cls_val)
        detections.append(
            FaceDetection(
                bbox_xyxy=(float(box[0]), float(box[1]), float(box[2]), float(box[3])),
                confidence=float(conf),
                class_id=cls_id,
                class_name=str(names.get(cls_id, "Face")),
            )
        )

    detections.sort(key=lambda d: d.confidence, reverse=True)
    return detections


def detect_faces(
    image_bgr: np.ndarray,
    *,
    conf_threshold: float = 0.25,
    imgsz: int = 640,
    iou: float = 0.50,
) -> list[FaceDetection]:
    """
    Run CPU YOLOv8 face detection on a BGR numpy image.

    Returns detections sorted from highest to lowest confidence.
    """
    return _predict_single_image(
        image_bgr,
        conf_threshold=conf_threshold,
        imgsz=imgsz,
        iou=iou,
        max_det=300,
    )


def _box_iou_and_iomin(
    box_a: Tuple[float, float, float, float],
    box_b: Tuple[float, float, float, float],
) -> tuple[float, float]:
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0, 0.0
    area_a = max(1e-6, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(1e-6, (bx2 - bx1) * (by2 - by1))
    union = area_a + area_b - inter
    return inter / max(1e-6, union), inter / min(area_a, area_b)


def _merge_detections_nms(
    candidates: list[tuple[FaceDetection, bool]],
    *,
    iou_threshold: float = 0.45,
    iomin_threshold: float = 0.68,
) -> list[FaceDetection]:
    """
    Merge full-frame and overlapping-tile detections without dropping distinct adjacent faces.
    Each candidate is `(detection, touches_internal_tile_edge)`.
    Full-face (non-clipped) detections are prioritized over tile-edge slivers.
    """
    ranked = sorted(
        candidates,
        key=lambda item: (not item[1], item[0].confidence),
        reverse=True,
    )
    kept: list[FaceDetection] = []
    for det, _clipped in ranked:
        duplicate = False
        for existing in kept:
            iou, iomin = _box_iou_and_iomin(det.bbox_xyxy, existing.bbox_xyxy)
            if iou >= iou_threshold or iomin >= iomin_threshold:
                duplicate = True
                break
        if not duplicate:
            kept.append(det)
    kept.sort(key=lambda d: d.confidence, reverse=True)
    return kept


def _compute_tile_windows(
    img_w: int,
    img_h: int,
    *,
    rows: int,
    cols: int,
    overlap: float = 0.25,
) -> list[tuple[int, int, int, int]]:
    """Compute overlapping tile `(x1, y1, x2, y2)` regions covering the whole frame."""
    tile_w = int(math.ceil(img_w / max(1, cols - (cols - 1) * overlap)))
    tile_h = int(math.ceil(img_h / max(1, rows - (rows - 1) * overlap)))
    tile_w = max(320, min(img_w, tile_w))
    tile_h = max(320, min(img_h, tile_h))

    step_x = max(1, int(round(tile_w * (1.0 - overlap))))
    step_y = max(1, int(round(tile_h * (1.0 - overlap))))

    xs: list[int] = []
    x = 0
    while x < img_w:
        x1 = min(x, max(0, img_w - tile_w))
        if not xs or xs[-1] != x1:
            xs.append(x1)
        if x1 + tile_w >= img_w:
            break
        x += step_x

    ys: list[int] = []
    y = 0
    while y < img_h:
        y1 = min(y, max(0, img_h - tile_h))
        if not ys or ys[-1] != y1:
            ys.append(y1)
        if y1 + tile_h >= img_h:
            break
        y += step_y

    windows: list[tuple[int, int, int, int]] = []
    for y1 in ys:
        y2 = min(img_h, y1 + tile_h)
        for x1 in xs:
            x2 = min(img_w, x1 + tile_w)
            windows.append((x1, y1, x2, y2))
    return windows


def detect_faces_crowded(
    image_bgr: np.ndarray,
    *,
    conf_threshold: float = 0.25,
    iou_nms: float = 0.45,
) -> list[FaceDetection]:
    """
    High-recall multi-scale + overlapping-tile YOLO face detector designed for crowded
    classrooms (including 70+ students and small background faces).

    Uses ONLY `yolov8n_100e.pt` on CPU.
    """
    if image_bgr is None or image_bgr.size == 0:
        raise VisionInferenceError("Cannot run face detection on an empty image.")

    img_h, img_w = image_bgr.shape[:2]
    max_dim = max(img_w, img_h)

    # Pass 1: Full-frame high-resolution inference (preserving nearby faces with iou=0.55)
    full_imgsz = 1280 if max_dim >= 900 else (960 if max_dim > 640 else 640)
    full_dets = _predict_single_image(
        image_bgr,
        conf_threshold=conf_threshold,
        imgsz=full_imgsz,
        iou=0.55,
        max_det=300,
    )
    candidates: list[tuple[FaceDetection, bool]] = [(d, False) for d in full_dets]

    # Pass 2: Overlapping tiled inference for dense/crowded/high-resolution classrooms
    if max_dim >= 1400 or len(full_dets) >= 4:
        if max_dim >= 1800 or len(full_dets) >= 12:
            rows = 3 if img_h >= img_w * 0.75 else 2
            cols = 3 if img_w >= img_h * 0.75 else 2
        else:
            rows, cols = 2, 2

        windows = _compute_tile_windows(img_w, img_h, rows=rows, cols=cols, overlap=0.25)
        for tx1, ty1, tx2, ty2 in windows:
            tile = image_bgr[ty1:ty2, tx1:tx2]
            tile_max = max(tile.shape[0], tile.shape[1])
            tile_imgsz = 960 if tile_max > 900 else 640
            tile_dets = _predict_single_image(
                tile,
                conf_threshold=conf_threshold,
                imgsz=tile_imgsz,
                iou=0.55,
                max_det=300,
            )
            tile_w = tx2 - tx1
            tile_h = ty2 - ty1
            for td in tile_dets:
                lx1, ly1, lx2, ly2 = td.bbox_xyxy
                box_short = min(lx2 - lx1, ly2 - ly1)
                # Large faces are reliably seen in Pass 1; require higher confidence for large tile-only boxes
                if box_short > 95.0 and td.confidence < 0.40:
                    continue
                touches_internal = (
                    (tx1 > 0 and lx1 <= 3.0)
                    or (ty1 > 0 and ly1 <= 3.0)
                    or (tx2 < img_w and lx2 >= tile_w - 3.0)
                    or (ty2 < img_h and ly2 >= tile_h - 3.0)
                )
                global_det = FaceDetection(
                    bbox_xyxy=(lx1 + tx1, ly1 + ty1, lx2 + tx1, ly2 + ty1),
                    confidence=td.confidence,
                    class_id=td.class_id,
                    class_name=td.class_name,
                )
                candidates.append((global_det, touches_internal))

    return _merge_detections_nms(candidates, iou_threshold=iou_nms, iomin_threshold=0.68)
