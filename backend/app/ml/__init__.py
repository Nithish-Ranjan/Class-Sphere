"""Isolated local CPU computer vision pipeline for Class Sphere (YOLOv8 Face + ArcFace ONNX)."""

from app.ml.arcface_recognizer import cosine_similarity, extract_arcface_embedding
from app.ml.face_pipeline import (
    ClassroomExtractionResult,
    ClassroomFaceEmbedding,
    SingleFaceResult,
    detect_and_embed_classroom_faces,
    extract_single_face_embedding,
    verify_student_two_photo,
)
from app.ml.preprocessing import PREPROCESSING_VERSION, VisionInferenceError
from app.ml.yolo_detector import detect_faces

__all__ = [
    "ClassroomExtractionResult",
    "ClassroomFaceEmbedding",
    "PREPROCESSING_VERSION",
    "SingleFaceResult",
    "VisionInferenceError",
    "cosine_similarity",
    "detect_and_embed_classroom_faces",
    "detect_faces",
    "extract_arcface_embedding",
    "extract_single_face_embedding",
    "verify_student_two_photo",
]
