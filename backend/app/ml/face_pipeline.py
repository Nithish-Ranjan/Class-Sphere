"""End-to-end local CPU face verification pipeline for enrollment, selfies, and classrooms."""

from dataclasses import dataclass, field
import time
from typing import Literal, Optional, Sequence, Tuple

import numpy as np

from app.core.config import get_settings
from app.ml.arcface_recognizer import cosine_similarity, extract_arcface_embedding
from app.ml.calibration import (
    CALIBRATED_ACCEPTANCE_THRESHOLD,
    calibrated_confidence_pct,
    is_confident_calibrated_match,
)
from app.ml.preprocessing import (
    PREPROCESSING_VERSION,
    FaceQualityResult,
    VisionInferenceError,
    decode_image_bytes,
    enhance_image_for_blur_recovery,
    evaluate_face_crop_quality,
    preprocess_face_bbox_for_arcface,
)
from app.ml.yolo_detector import (
    FaceDetection,
    _merge_detections_nms,
    detect_faces,
    detect_faces_crowded,
)


@dataclass(frozen=True)
class SingleFaceResult:
    """Result of single-face enrollment or student selfie processing."""

    status: Literal["ok", "rejected", "uncertain"]
    embedding: Optional[list[float]]
    preprocessing_version: str
    detected_face_count: int
    quality: Optional[FaceQualityResult]
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ClassroomFaceEmbedding:
    """Valid detected & embedded face within a faculty classroom photograph."""

    face_index: int
    bbox_xyxy: Tuple[float, float, float, float]
    confidence: float
    quality: FaceQualityResult
    embedding: list[float]


@dataclass(frozen=True)
class ClassroomDetectedFace:
    """Every face detection in a classroom photograph (usable or poor quality)."""

    face_index: int
    bbox_xyxy: Tuple[float, float, float, float]
    detection_confidence: float
    usable: bool
    quality: FaceQualityResult
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ClassroomExtractionResult:
    """All faces detected in a classroom photograph along with unusable-face diagnostics."""

    status: Literal["ok", "no_faces", "unusable"]
    total_detections: int
    usable_faces: list[ClassroomFaceEmbedding] = field(default_factory=list)
    all_detections: list[ClassroomDetectedFace] = field(default_factory=list)
    unusable_count: int = 0
    reasons: list[str] = field(default_factory=list)
    preprocessing_version: str = PREPROCESSING_VERSION
    image_width: int = 0
    image_height: int = 0
    processing_ms: int = 0


@dataclass(frozen=True)
class StudentTwoPhotoDecision:
    """Combined selfie-vs-reference and classroom-photo verification verdict for one student."""

    selfie_status: Literal["verified", "uncertain", "failed", "missing"]
    selfie_similarity: Optional[float]
    classroom_status: Literal["matched", "not_found", "uncertain", "missing"]
    classroom_similarity_ref: Optional[float]
    classroom_similarity_selfie: Optional[float]
    matched_face_index: Optional[int]
    final_status: Literal["present", "not_sure", "absent"]
    decision_reasons: list[str] = field(default_factory=list)


def extract_single_face_embedding(
    raw_bytes: bytes,
    *,
    mode: Literal["enrollment", "selfie"] = "enrollment",
) -> SingleFaceResult:
    """
    Detect a single sharp face in an uploaded image and return its 512-D L2-normalized embedding.

    - Enrollment mode (`mode="enrollment"`): strictly rejects 0 faces, >1 faces, or poor quality.
    - Selfie mode (`mode="selfie"`): marks 0 faces, >1 faces, or poor quality as `uncertain` so
      attendance flows safely to `NOT SURE — MANUAL REVIEW`.
    """
    settings = get_settings()
    min_conf = settings.FACE_ENROLLMENT_CONFIDENCE
    min_size = settings.FACE_ENROLLMENT_MIN_SIZE_PX if mode == "enrollment" else settings.FACE_MIN_SIZE_PX

    try:
        image_bgr = decode_image_bytes(raw_bytes)
        detections: list[FaceDetection] = detect_faces(
            image_bgr,
            conf_threshold=min(min_conf, 0.30),
        )
    except VisionInferenceError as exc:
        return SingleFaceResult(
            status="rejected" if mode == "enrollment" else "uncertain",
            embedding=None,
            preprocessing_version=PREPROCESSING_VERSION,
            detected_face_count=0,
            quality=None,
            reasons=[str(exc)],
        )

    strong_detections = [d for d in detections if d.confidence >= min_conf]

    if len(detections) == 0 or len(strong_detections) == 0:
        return SingleFaceResult(
            status="rejected" if mode == "enrollment" else "uncertain",
            embedding=None,
            preprocessing_version=PREPROCESSING_VERSION,
            detected_face_count=0,
            quality=None,
            reasons=["No clear face was detected in the image."],
        )

    if len(strong_detections) > 1:
        return SingleFaceResult(
            status="rejected" if mode == "enrollment" else "uncertain",
            embedding=None,
            preprocessing_version=PREPROCESSING_VERSION,
            detected_face_count=len(strong_detections),
            quality=None,
            reasons=[
                f"Detected {len(strong_detections)} faces. Exactly one clear face is required."
            ],
        )

    det = strong_detections[0]
    quality = evaluate_face_crop_quality(
        image_bgr,
        det.bbox_xyxy,
        confidence=det.confidence,
        min_confidence=min_conf,
        min_size_px=min_size,
        min_blur_laplacian=settings.FACE_BLUR_MIN_LAPLACIAN,
        min_brightness=settings.FACE_MIN_BRIGHTNESS,
        max_brightness=settings.FACE_MAX_BRIGHTNESS,
    )
    if not quality.usable:
        return SingleFaceResult(
            status="rejected" if mode == "enrollment" else "uncertain",
            embedding=None,
            preprocessing_version=PREPROCESSING_VERSION,
            detected_face_count=1,
            quality=quality,
            reasons=quality.reasons,
        )

    try:
        tensor = preprocess_face_bbox_for_arcface(image_bgr, det.bbox_xyxy)
        emb = extract_arcface_embedding(tensor)
    except VisionInferenceError as exc:
        return SingleFaceResult(
            status="rejected" if mode == "enrollment" else "uncertain",
            embedding=None,
            preprocessing_version=PREPROCESSING_VERSION,
            detected_face_count=1,
            quality=quality,
            reasons=[str(exc)],
        )

    return SingleFaceResult(
        status="ok",
        embedding=emb.tolist(),
        preprocessing_version=PREPROCESSING_VERSION,
        detected_face_count=1,
        quality=quality,
        reasons=[],
    )


def detect_and_embed_classroom_faces(raw_bytes: bytes) -> ClassroomExtractionResult:
    """
    Validate classroom image quality, run multi-scale & overlapping-tile YOLO face detection
    (plus mild-blur recovery pass if needed), and extract ArcFace embeddings for usable faces.

    Returns:
      - status="unusable": image corrupted, severely blurry/dark/overexposed, or all detected
        faces failed quality checks (caller must reject photo and request another upload).
      - status="no_faces": sharp, well-lit valid-quality photo with 0 faces detected.
      - status="ok": at least one usable face extracted.
    """
    import cv2

    t0 = time.perf_counter()
    settings = get_settings()
    try:
        image_bgr = decode_image_bytes(raw_bytes)
    except VisionInferenceError as exc:
        return ClassroomExtractionResult(
            status="unusable",
            total_detections=0,
            reasons=[str(exc)],
            processing_ms=int(round((time.perf_counter() - t0) * 1000)),
        )

    img_h, img_w = image_bgr.shape[:2]
    if min(img_h, img_w) < 120:
        return ClassroomExtractionResult(
            status="unusable",
            total_detections=0,
            reasons=[f"Classroom image resolution too small ({img_w}x{img_h}px)."],
            image_width=img_w,
            image_height=img_h,
            processing_ms=int(round((time.perf_counter() - t0) * 1000)),
        )

    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    gray_640 = cv2.resize(gray, (640, 480), interpolation=cv2.INTER_AREA)
    frame_blur_var = float(cv2.Laplacian(gray_640, cv2.CV_64F).var())
    frame_brightness = float(np.mean(gray_640))

    if frame_brightness < 20.0:
        return ClassroomExtractionResult(
            status="unusable",
            total_detections=0,
            reasons=[f"Classroom photograph is too dark/underexposed (mean luminance {frame_brightness:.1f})."],
            image_width=img_w,
            image_height=img_h,
            processing_ms=int(round((time.perf_counter() - t0) * 1000)),
        )
    if frame_brightness > 245.0:
        return ClassroomExtractionResult(
            status="unusable",
            total_detections=0,
            reasons=[f"Classroom photograph is washed out/overexposed (mean luminance {frame_brightness:.1f})."],
            image_width=img_w,
            image_height=img_h,
            processing_ms=int(round((time.perf_counter() - t0) * 1000)),
        )
    if frame_blur_var < 10.0:
        return ClassroomExtractionResult(
            status="unusable",
            total_detections=0,
            reasons=[
                f"Classroom photograph is too blurry for reliable face detection (sharpness {frame_blur_var:.1f} < 10.0)."
            ],
            image_width=img_w,
            image_height=img_h,
            processing_ms=int(round((time.perf_counter() - t0) * 1000)),
        )

    det_conf = min(settings.FACE_DETECTION_CONFIDENCE, 0.25)
    try:
        detections = detect_faces_crowded(
            image_bgr,
            conf_threshold=det_conf,
        )
        # Second-pass enhancement for slightly blurry or borderline-lit scenes
        if frame_blur_var < 28.0 or frame_brightness < 55.0:
            enhanced = enhance_image_for_blur_recovery(image_bgr)
            enhanced_dets = detect_faces_crowded(
                enhanced,
                conf_threshold=det_conf,
            )
            if enhanced_dets:
                combined_candidates = [(d, False) for d in detections] + [
                    (d, True) for d in enhanced_dets
                ]
                detections = _merge_detections_nms(combined_candidates)
    except VisionInferenceError as exc:
        return ClassroomExtractionResult(
            status="unusable",
            total_detections=0,
            reasons=[str(exc)],
            image_width=img_w,
            image_height=img_h,
            processing_ms=int(round((time.perf_counter() - t0) * 1000)),
        )

    if not detections:
        return ClassroomExtractionResult(
            status="no_faces",
            total_detections=0,
            reasons=["No faces were detected in this valid-quality classroom photograph."],
            image_width=img_w,
            image_height=img_h,
            processing_ms=int(round((time.perf_counter() - t0) * 1000)),
        )

    usable_faces: list[ClassroomFaceEmbedding] = []
    all_detections: list[ClassroomDetectedFace] = []
    unusable_reasons: list[str] = []
    unusable_count = 0

    for idx, det in enumerate(detections):
        quality = evaluate_face_crop_quality(
            image_bgr,
            det.bbox_xyxy,
            confidence=det.confidence,
            min_confidence=det_conf,
            min_size_px=settings.FACE_MIN_SIZE_PX,
            min_blur_laplacian=settings.FACE_CLASSROOM_BLUR_MIN_LAPLACIAN,
            min_brightness=settings.FACE_MIN_BRIGHTNESS,
            max_brightness=settings.FACE_MAX_BRIGHTNESS,
            max_clipped_ratio=0.35,
        )
        if not quality.usable:
            unusable_count += 1
            unusable_reasons.append(f"Face #{idx + 1}: {'; '.join(quality.reasons)}")
            all_detections.append(
                ClassroomDetectedFace(
                    face_index=idx,
                    bbox_xyxy=det.bbox_xyxy,
                    detection_confidence=det.confidence,
                    usable=False,
                    quality=quality,
                    reasons=list(quality.reasons),
                )
            )
            continue

        try:
            tensor = preprocess_face_bbox_for_arcface(image_bgr, det.bbox_xyxy)
            emb = extract_arcface_embedding(tensor)
        except VisionInferenceError as exc:
            unusable_count += 1
            unusable_reasons.append(f"Face #{idx + 1}: {exc}")
            all_detections.append(
                ClassroomDetectedFace(
                    face_index=idx,
                    bbox_xyxy=det.bbox_xyxy,
                    detection_confidence=det.confidence,
                    usable=False,
                    quality=quality,
                    reasons=[str(exc)],
                )
            )
            continue

        all_detections.append(
            ClassroomDetectedFace(
                face_index=idx,
                bbox_xyxy=det.bbox_xyxy,
                detection_confidence=det.confidence,
                usable=True,
                quality=quality,
                reasons=[],
            )
        )
        usable_faces.append(
            ClassroomFaceEmbedding(
                face_index=idx,
                bbox_xyxy=det.bbox_xyxy,
                confidence=det.confidence,
                quality=quality,
                embedding=emb.tolist(),
            )
        )

    elapsed_ms = int(round((time.perf_counter() - t0) * 1000))
    if not usable_faces:
        return ClassroomExtractionResult(
            status="unusable",
            total_detections=len(detections),
            usable_faces=[],
            all_detections=all_detections,
            unusable_count=unusable_count,
            reasons=unusable_reasons[:10]
            or ["Detected face(s) did not pass size, sharpness, lighting, or framing quality checks."],
            image_width=img_w,
            image_height=img_h,
            processing_ms=elapsed_ms,
        )

    return ClassroomExtractionResult(
        status="ok",
        total_detections=len(detections),
        usable_faces=usable_faces,
        all_detections=all_detections,
        unusable_count=unusable_count,
        reasons=unusable_reasons[:10],
        image_width=img_w,
        image_height=img_h,
        processing_ms=elapsed_ms,
    )


def verify_student_two_photo(
    *,
    reference_embedding: Sequence[float] | None,
    reference_preprocessing_version: str | None,
    selfie_embedding: Sequence[float] | None,
    selfie_extraction_ok: bool,
    selfie_reasons: Sequence[str],
    classroom_faces: Sequence[ClassroomFaceEmbedding],
    classroom_extraction_reasons: Sequence[str],
) -> StudentTwoPhotoDecision:
    """
    Evaluate visual checks for a student using calibrated ArcFace confidence (> 85%).
    Preserved for unit/pipeline verification compatibility.
    """
    settings = get_settings()
    reasons: list[str] = []

    if reference_embedding is None:
        return StudentTwoPhotoDecision(
            selfie_status="uncertain",
            selfie_similarity=None,
            classroom_status="missing" if not classroom_faces else "uncertain",
            classroom_similarity_ref=None,
            classroom_similarity_selfie=None,
            matched_face_index=None,
            final_status="not_sure",
            decision_reasons=["Student does not have a registered reference face embedding."],
        )

    if reference_preprocessing_version and reference_preprocessing_version != PREPROCESSING_VERSION:
        return StudentTwoPhotoDecision(
            selfie_status="uncertain",
            selfie_similarity=None,
            classroom_status="uncertain",
            classroom_similarity_ref=None,
            classroom_similarity_selfie=None,
            matched_face_index=None,
            final_status="not_sure",
            decision_reasons=[
                f"Reference embedding preprocessing version '{reference_preprocessing_version}' "
                f"differs from active pipeline '{PREPROCESSING_VERSION}'."
            ],
        )

    selfie_sim: Optional[float] = None
    selfie_status: Literal["verified", "uncertain", "failed", "missing"]
    if not selfie_extraction_ok or selfie_embedding is None:
        selfie_status = "uncertain"
        reasons.extend(selfie_reasons or ["Selfie face quality/detection check was uncertain."])
    else:
        selfie_sim = round(cosine_similarity(selfie_embedding, reference_embedding), 4)
        if is_confident_calibrated_match(
            selfie_sim, min_calibrated_confidence=settings.FACE_CALIBRATED_CONFIDENCE_THRESHOLD
        ):
            selfie_status = "verified"
        else:
            selfie_status = "uncertain"
            reasons.append(
                f"Selfie calibrated confidence ({calibrated_confidence_pct(selfie_sim):.1f}%) "
                f"did not exceed the {int(CALIBRATED_ACCEPTANCE_THRESHOLD * 100)}% acceptance threshold."
            )

    if not classroom_faces:
        reasons.extend(
            classroom_extraction_reasons or ["No usable faces were extracted from the classroom photo."]
        )
        return StudentTwoPhotoDecision(
            selfie_status=selfie_status,
            selfie_similarity=selfie_sim,
            classroom_status="uncertain" if classroom_extraction_reasons else "missing",
            classroom_similarity_ref=None,
            classroom_similarity_selfie=None,
            matched_face_index=None,
            final_status="not_sure",
            decision_reasons=reasons,
        )

    scored_faces: list[tuple[float, float, Optional[float], int]] = []
    for cf in classroom_faces:
        sim_ref = cosine_similarity(cf.embedding, reference_embedding)
        sim_selfie = cosine_similarity(cf.embedding, selfie_embedding) if selfie_embedding is not None else None
        combined = max(sim_ref, sim_selfie) if sim_selfie is not None else sim_ref
        scored_faces.append((combined, sim_ref, sim_selfie, cf.face_index))

    scored_faces.sort(key=lambda item: item[0], reverse=True)
    best_combined, best_ref, best_selfie, best_face_idx = scored_faces[0]
    second_combined = scored_faces[1][0] if len(scored_faces) > 1 else -1.0

    classroom_sim_ref = round(best_ref, 4)
    classroom_sim_selfie = round(best_selfie, 4) if best_selfie is not None else None
    threshold = settings.FACE_CLASSROOM_MATCH_THRESHOLD

    if not is_confident_calibrated_match(
        best_combined, min_calibrated_confidence=settings.FACE_CALIBRATED_CONFIDENCE_THRESHOLD
    ):
        if best_combined < settings.FACE_UNCERTAIN_FLOOR_SIMILARITY:
            classroom_status: Literal["matched", "not_found", "uncertain", "missing"] = "not_found"
        else:
            classroom_status = "uncertain"
        reasons.append(
            f"Calibrated matching confidence ({calibrated_confidence_pct(best_combined):.1f}%) "
            f"is at or below the {int(CALIBRATED_ACCEPTANCE_THRESHOLD * 100)}% acceptance threshold."
        )
    elif (
        len(scored_faces) > 1
        and second_combined >= threshold
        and (best_combined - second_combined) < settings.FACE_AMBIGUITY_MARGIN
    ):
        classroom_status = "uncertain"
        reasons.append(
            f"Ambiguous classroom match: top two faces scored within {settings.FACE_AMBIGUITY_MARGIN:.2f} margin."
        )
    else:
        classroom_status = "matched"

    final_status: Literal["present", "not_sure", "absent"] = (
        "present" if (selfie_status == "verified" and classroom_status == "matched") else "not_sure"
    )

    return StudentTwoPhotoDecision(
        selfie_status=selfie_status,
        selfie_similarity=selfie_sim,
        classroom_status=classroom_status,
        classroom_similarity_ref=classroom_sim_ref,
        classroom_similarity_selfie=classroom_sim_selfie,
        matched_face_index=best_face_idx if classroom_status in ("matched", "uncertain") else None,
        final_status=final_status,
        decision_reasons=reasons,
    )


@dataclass(frozen=True)
class EnrolledStudentCandidate:
    """Biometric profile and optional live selfie for one enrolled student in an attendance session."""

    student_id: int
    reference_embedding: Sequence[float]
    reference_preprocessing_version: str | None
    selfie_submitted: bool
    selfie_status: Literal["verified", "uncertain", "failed", "missing", "pending"]
    selfie_embedding: Sequence[float] | None
    selfie_similarity: Optional[float]
    selfie_reasons: Sequence[str] = field(default_factory=list)


@dataclass(frozen=True)
class ClassroomRosterDecision:
    """Provisional classroom verification verdict for an enrolled biometric student."""

    student_id: int
    selfie_status: Literal["verified", "uncertain", "failed", "missing", "pending"]
    selfie_similarity: Optional[float]
    classroom_status: Literal["matched", "not_found", "uncertain", "missing"]
    classroom_similarity_ref: Optional[float]
    classroom_similarity_selfie: Optional[float]
    calibrated_confidence_pct: Optional[float]
    matched_face_index: Optional[int]
    final_status: Literal["present", "not_sure", "pending"]
    decision_reasons: list[str] = field(default_factory=list)


def evaluate_classroom_roster(
    *,
    candidates: Sequence[EnrolledStudentCandidate],
    classroom_faces: Sequence[ClassroomFaceEmbedding],
    classroom_extraction_reasons: Sequence[str] = (),
) -> dict[int, ClassroomRosterDecision]:
    """
    Compare detected classroom faces against ALL registered biometric student profiles in the
    attendance session using calibrated confidence (> 85% -> PRESENT, <= 85% -> NOT SURE) and
    strict 1-to-1 face-to-student uniqueness so one face is never counted as multiple students.
    """
    settings = get_settings()
    min_calibrated = settings.FACE_CALIBRATED_CONFIDENCE_THRESHOLD
    uncertain_floor = settings.FACE_UNCERTAIN_FLOOR_SIMILARITY
    ambiguity_margin = settings.FACE_AMBIGUITY_MARGIN

    compatible: dict[int, EnrolledStudentCandidate] = {}
    score_matrix: dict[int, list[tuple[float, float, Optional[float], int]]] = {}
    face_to_student_scores: dict[int, list[tuple[float, int]]] = {
        cf.face_index: [] for cf in classroom_faces
    }
    decisions: dict[int, ClassroomRosterDecision] = {}

    for cand in candidates:
        if cand.reference_preprocessing_version and cand.reference_preprocessing_version != PREPROCESSING_VERSION:
            decisions[cand.student_id] = ClassroomRosterDecision(
                student_id=cand.student_id,
                selfie_status=cand.selfie_status,
                selfie_similarity=cand.selfie_similarity,
                classroom_status="uncertain",
                classroom_similarity_ref=None,
                classroom_similarity_selfie=None,
                calibrated_confidence_pct=None,
                matched_face_index=None,
                final_status="not_sure",
                decision_reasons=[
                    f"Reference embedding preprocessing version '{cand.reference_preprocessing_version}' "
                    f"differs from active pipeline '{PREPROCESSING_VERSION}'."
                ],
            )
            continue

        compatible[cand.student_id] = cand
        scored: list[tuple[float, float, Optional[float], int]] = []
        for cf in classroom_faces:
            sim_ref = cosine_similarity(cf.embedding, cand.reference_embedding)
            sim_selfie = (
                cosine_similarity(cf.embedding, cand.selfie_embedding)
                if cand.selfie_embedding is not None
                else None
            )
            combined = max(sim_ref, sim_selfie) if sim_selfie is not None else sim_ref
            scored.append((combined, sim_ref, sim_selfie, cf.face_index))
            face_to_student_scores[cf.face_index].append((combined, cand.student_id))

        scored.sort(key=lambda item: item[0], reverse=True)
        score_matrix[cand.student_id] = scored

    # Strict 1-to-1 greedy bipartite matching for unambiguous > 85% pairs
    # Pair entry: (combined, sim_ref, sim_selfie, student_id, face_index)
    eligible_pairs: list[tuple[float, float, Optional[float], int, int]] = []
    ambiguous_students: dict[int, tuple[str, int, float, Optional[float], float]] = {}

    for student_id, cand in compatible.items():
        scored_faces = score_matrix.get(student_id, [])
        if not scored_faces:
            continue
        best_combined, best_ref, best_selfie, best_face_idx = scored_faces[0]
        second_face_sim = scored_faces[1][0] if len(scored_faces) > 1 else -1.0

        competing = [
            sim for sim, other_id in face_to_student_scores.get(best_face_idx, [])
            if other_id != student_id
        ]
        best_other_student_sim = max(competing) if competing else -1.0

        if best_combined < uncertain_floor:
            continue

        face_ambiguous = (
            len(scored_faces) > 1
            and second_face_sim >= uncertain_floor
            and (best_combined - second_face_sim) < ambiguity_margin
        )
        student_ambiguous = (
            best_other_student_sim >= uncertain_floor
            and (best_combined - best_other_student_sim) < ambiguity_margin
        )

        if face_ambiguous:
            ambiguous_students[student_id] = (
                "Ambiguous match across multiple faces in classroom photo — manual review required.",
                best_face_idx,
                best_ref,
                best_selfie,
                best_combined,
            )
            continue
        if student_ambiguous:
            ambiguous_students[student_id] = (
                f"Uncertain identity: multiple registered students scored similarly on detected face #{best_face_idx + 1}.",
                best_face_idx,
                best_ref,
                best_selfie,
                best_combined,
            )
            continue

        for combined, sim_ref, sim_selfie, face_idx in scored_faces:
            if is_confident_calibrated_match(combined, min_calibrated_confidence=min_calibrated):
                # Ensure this face doesn't have an ambiguous tie among students
                face_scores_sorted = sorted(
                    face_to_student_scores.get(face_idx, []),
                    key=lambda x: x[0],
                    reverse=True,
                )
                top_stu_sim, top_stu_id = face_scores_sorted[0]
                second_stu_sim = face_scores_sorted[1][0] if len(face_scores_sorted) > 1 else -1.0
                if (
                    top_stu_id == student_id
                    and not (second_stu_sim >= uncertain_floor and (top_stu_sim - second_stu_sim) < ambiguity_margin)
                ):
                    eligible_pairs.append((combined, sim_ref, sim_selfie, student_id, face_idx))

    eligible_pairs.sort(key=lambda x: x[0], reverse=True)
    assigned_face_to_student: dict[int, int] = {}
    assigned_student_match: dict[int, tuple[float, float, Optional[float], int]] = {}
    for combined, sim_ref, sim_selfie, stu_id, face_idx in eligible_pairs:
        if stu_id in assigned_student_match or face_idx in assigned_face_to_student:
            continue
        assigned_face_to_student[face_idx] = stu_id
        assigned_student_match[stu_id] = (combined, sim_ref, sim_selfie, face_idx)

    for student_id, cand in compatible.items():
        reasons: list[str] = []
        if cand.selfie_submitted and cand.selfie_status != "verified":
            reasons.extend(cand.selfie_reasons or ["Submitted selfie failed/uncertain check."])

        scored_faces = score_matrix.get(student_id, [])
        if not scored_faces:
            if cand.selfie_submitted and cand.selfie_status != "verified":
                decisions[student_id] = ClassroomRosterDecision(
                    student_id=student_id,
                    selfie_status=cand.selfie_status,
                    selfie_similarity=cand.selfie_similarity,
                    classroom_status="not_found",
                    classroom_similarity_ref=None,
                    classroom_similarity_selfie=None,
                    calibrated_confidence_pct=None,
                    matched_face_index=None,
                    final_status="not_sure",
                    decision_reasons=reasons,
                )
            else:
                decisions[student_id] = ClassroomRosterDecision(
                    student_id=student_id,
                    selfie_status=cand.selfie_status,
                    selfie_similarity=cand.selfie_similarity,
                    classroom_status="not_found",
                    classroom_similarity_ref=None,
                    classroom_similarity_selfie=None,
                    calibrated_confidence_pct=None,
                    matched_face_index=None,
                    final_status="pending",
                    decision_reasons=list(classroom_extraction_reasons)
                    or ["Not detected in classroom photograph — pending until attendance closes."],
                )
            continue

        if student_id in assigned_student_match:
            best_combined, best_ref, best_selfie, best_face_idx = assigned_student_match[student_id]
            conf_pct = calibrated_confidence_pct(best_combined)
            if cand.selfie_submitted and cand.selfie_status != "verified":
                decisions[student_id] = ClassroomRosterDecision(
                    student_id=student_id,
                    selfie_status=cand.selfie_status,
                    selfie_similarity=cand.selfie_similarity,
                    classroom_status="matched",
                    classroom_similarity_ref=round(best_ref, 4),
                    classroom_similarity_selfie=round(best_selfie, 4) if best_selfie is not None else None,
                    calibrated_confidence_pct=conf_pct,
                    matched_face_index=best_face_idx,
                    final_status="not_sure",
                    decision_reasons=reasons,
                )
            else:
                decisions[student_id] = ClassroomRosterDecision(
                    student_id=student_id,
                    selfie_status=cand.selfie_status,
                    selfie_similarity=cand.selfie_similarity,
                    classroom_status="matched",
                    classroom_similarity_ref=round(best_ref, 4),
                    classroom_similarity_selfie=round(best_selfie, 4) if best_selfie is not None else None,
                    calibrated_confidence_pct=conf_pct,
                    matched_face_index=best_face_idx,
                    final_status="present",
                    decision_reasons=[
                        f"Matched registered reference profile in classroom photograph ({conf_pct:.1f}% calibrated confidence)."
                    ],
                )
            continue

        if student_id in ambiguous_students:
            amb_msg, best_face_idx, best_ref, best_selfie, best_combined = ambiguous_students[student_id]
            reasons.append(amb_msg)
            decisions[student_id] = ClassroomRosterDecision(
                student_id=student_id,
                selfie_status=cand.selfie_status,
                selfie_similarity=cand.selfie_similarity,
                classroom_status="uncertain",
                classroom_similarity_ref=round(best_ref, 4),
                classroom_similarity_selfie=round(best_selfie, 4) if best_selfie is not None else None,
                calibrated_confidence_pct=calibrated_confidence_pct(best_combined),
                matched_face_index=best_face_idx,
                final_status="not_sure",
                decision_reasons=reasons,
            )
            continue

        best_combined, best_ref, best_selfie, best_face_idx = scored_faces[0]
        conf_pct = calibrated_confidence_pct(best_combined)
        if best_combined < uncertain_floor:
            if cand.selfie_submitted and cand.selfie_status != "verified":
                decisions[student_id] = ClassroomRosterDecision(
                    student_id=student_id,
                    selfie_status=cand.selfie_status,
                    selfie_similarity=cand.selfie_similarity,
                    classroom_status="not_found",
                    classroom_similarity_ref=round(best_ref, 4),
                    classroom_similarity_selfie=round(best_selfie, 4) if best_selfie is not None else None,
                    calibrated_confidence_pct=conf_pct,
                    matched_face_index=None,
                    final_status="not_sure",
                    decision_reasons=reasons + ["Student not confidently matched in classroom photograph."],
                )
            else:
                decisions[student_id] = ClassroomRosterDecision(
                    student_id=student_id,
                    selfie_status=cand.selfie_status,
                    selfie_similarity=cand.selfie_similarity,
                    classroom_status="not_found",
                    classroom_similarity_ref=round(best_ref, 4),
                    classroom_similarity_selfie=round(best_selfie, 4) if best_selfie is not None else None,
                    calibrated_confidence_pct=conf_pct,
                    matched_face_index=None,
                    final_status="pending",
                    decision_reasons=[
                        "Not detected in classroom photograph — pending until attendance closes."
                    ],
                )
        else:
            reasons.append(
                f"Calibrated matching confidence ({conf_pct:.1f}%) is at or below the "
                f"{int(min_calibrated * 100)}% acceptance threshold — manual review required."
            )
            decisions[student_id] = ClassroomRosterDecision(
                student_id=student_id,
                selfie_status=cand.selfie_status,
                selfie_similarity=cand.selfie_similarity,
                classroom_status="uncertain",
                classroom_similarity_ref=round(best_ref, 4),
                classroom_similarity_selfie=round(best_selfie, 4) if best_selfie is not None else None,
                calibrated_confidence_pct=conf_pct,
                matched_face_index=best_face_idx if best_face_idx not in assigned_face_to_student else None,
                final_status="not_sure",
                decision_reasons=reasons,
            )

    return decisions
