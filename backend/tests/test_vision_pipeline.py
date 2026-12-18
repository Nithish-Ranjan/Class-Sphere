"""Real CPU inference tests for the YOLOv8 Face detector, preprocessing, and ArcFace ONNX pipeline."""

from pathlib import Path

import cv2
import numpy as np

from app.ml.arcface_recognizer import cosine_similarity, extract_arcface_embedding
from app.ml.face_pipeline import (
    detect_and_embed_classroom_faces,
    extract_single_face_embedding,
    verify_student_two_photo,
)
from app.ml.preprocessing import (
    PREPROCESSING_VERSION,
    decode_image_bytes,
    preprocess_face_bbox_for_arcface,
)
from app.ml.yolo_detector import detect_faces


def _assets_dir() -> Path:
    import ultralytics

    return Path(ultralytics.__file__).resolve().parent / "assets"


def test_yolo_face_detector_independent():
    """Verify yolov8n_100e.pt detects real faces on CPU and returns empty on blank canvas."""
    zidane_bytes = (_assets_dir() / "zidane.jpg").read_bytes()
    img = decode_image_bytes(zidane_bytes)
    detections = detect_faces(img, conf_threshold=0.40)

    assert len(detections) == 2
    assert all(d.class_name == "Face" and d.confidence >= 0.40 for d in detections)

    blank = np.full((320, 320, 3), 200, dtype=np.uint8)
    assert detect_faces(blank, conf_threshold=0.40) == []


def test_arcface_onnx_independent_and_preprocessing():
    """Verify w600k_r50.onnx produces unit-norm 512-D embeddings from square-padded RGB [-1, 1] NCHW."""
    zidane_bytes = (_assets_dir() / "zidane.jpg").read_bytes()
    img = decode_image_bytes(zidane_bytes)
    detections = detect_faces(img, conf_threshold=0.40)
    assert len(detections) == 2

    tensor_0 = preprocess_face_bbox_for_arcface(img, detections[0].bbox_xyxy)
    tensor_1 = preprocess_face_bbox_for_arcface(img, detections[1].bbox_xyxy)

    assert tensor_0.shape == (1, 3, 112, 112)
    assert tensor_0.dtype == np.float32
    assert -1.01 <= float(tensor_0.min()) <= 1.01
    assert -1.01 <= float(tensor_0.max()) <= 1.01

    emb_0 = extract_arcface_embedding(tensor_0)
    emb_1 = extract_arcface_embedding(tensor_1)

    assert emb_0.shape == (512,)
    assert abs(float(np.linalg.norm(emb_0)) - 1.0) < 1e-4
    # Two distinct individuals must have low cosine similarity
    cross_sim = cosine_similarity(emb_0, emb_1)
    assert cross_sim < 0.25


def test_full_pipeline_enrollment_blur_multiface_and_two_photo_matching():
    """Test single-face enrollment/selfie checks, blur & multi-face rejection, and classroom match."""
    zidane_path = _assets_dir() / "zidane.jpg"
    zidane_bytes = zidane_path.read_bytes()
    img = decode_image_bytes(zidane_bytes)
    detections = detect_faces(img, conf_threshold=0.40)
    assert len(detections) == 2

    # Build a single-person portrait crop around face 0 (simulating student A's reference photo)
    x1, y1, x2, y2 = [int(round(v)) for v in detections[0].bbox_xyxy]
    h, w = img.shape[:2]
    pad_x = max(40, (x2 - x1))
    pad_y = max(40, (y2 - y1))
    portrait_a = img[max(0, y1 - pad_y) : min(h, y2 + pad_y), max(0, x1 - pad_x) : min(w, x2 + pad_x)]
    _, ref_jpg = cv2.imencode(".jpg", portrait_a)
    ref_res = extract_single_face_embedding(ref_jpg.tobytes(), mode="enrollment")
    assert ref_res.status == "ok", f"Unexpected rejection: {ref_res.reasons}"
    assert ref_res.preprocessing_version == PREPROCESSING_VERSION
    assert ref_res.embedding is not None and len(ref_res.embedding) == 512

    # Slightly brightness-adjusted + re-cropped selfie of same person A
    selfie_aug = np.clip(portrait_a.astype(np.int16) + 18, 0, 255).astype(np.uint8)
    _, selfie_jpg = cv2.imencode(".jpg", selfie_aug)
    selfie_res = extract_single_face_embedding(selfie_jpg.tobytes(), mode="selfie")
    assert selfie_res.status == "ok" and selfie_res.embedding is not None

    # Classroom image with 2 people -> detects both
    classroom_res = detect_and_embed_classroom_faces(zidane_bytes)
    assert classroom_res.status == "ok"
    assert len(classroom_res.usable_faces) == 2

    # Verified Present decision for Person A
    decision = verify_student_two_photo(
        reference_embedding=ref_res.embedding,
        reference_preprocessing_version=PREPROCESSING_VERSION,
        selfie_embedding=selfie_res.embedding,
        selfie_extraction_ok=True,
        selfie_reasons=[],
        classroom_faces=classroom_res.usable_faces,
        classroom_extraction_reasons=classroom_res.reasons,
    )
    assert decision.selfie_status == "verified"
    assert decision.classroom_status == "matched"
    assert decision.final_status == "present"
    assert decision.selfie_similarity is not None and decision.selfie_similarity >= 0.80
    assert decision.classroom_similarity_ref is not None and decision.classroom_similarity_ref >= 0.70

    # Multi-face selfie (submitting group photo as single selfie) must be rejected/uncertain
    multi_selfie = extract_single_face_embedding(zidane_bytes, mode="selfie")
    assert multi_selfie.status == "uncertain"
    assert multi_selfie.detected_face_count == 2

    # Heavily blurred face crop must be rejected / marked uncertain
    blurred_portrait = cv2.GaussianBlur(portrait_a, (35, 35), 15)
    _, blur_jpg = cv2.imencode(".jpg", blurred_portrait)
    blur_res = extract_single_face_embedding(blur_jpg.tobytes(), mode="enrollment")
    assert blur_res.status == "rejected"

    # Negative match: compare Person A's reference & selfie against Person B-only classroom crop
    bx1, by1, bx2, by2 = [int(round(v)) for v in detections[1].bbox_xyxy]
    portrait_b = img[max(0, by1 - pad_y) : min(h, by2 + pad_y), max(0, bx1 - pad_x) : min(w, bx2 + pad_x)]
    _, b_jpg = cv2.imencode(".jpg", portrait_b)
    b_classroom = detect_and_embed_classroom_faces(b_jpg.tobytes())
    assert len(b_classroom.usable_faces) == 1

    neg_decision = verify_student_two_photo(
        reference_embedding=ref_res.embedding,
        reference_preprocessing_version=PREPROCESSING_VERSION,
        selfie_embedding=selfie_res.embedding,
        selfie_extraction_ok=True,
        selfie_reasons=[],
        classroom_faces=b_classroom.usable_faces,
        classroom_extraction_reasons=[],
    )
    assert neg_decision.classroom_status == "not_found"
    assert neg_decision.final_status == "not_sure"
