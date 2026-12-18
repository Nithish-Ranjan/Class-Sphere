"""Isolated CPU ArcFace ONNX recognition loader using strictly `w600k_r50.onnx`."""

from functools import lru_cache
from threading import Lock

import numpy as np
import onnxruntime as ort

from app.core.config import get_settings
from app.ml.preprocessing import VisionInferenceError

_ONNX_RUN_LOCK = Lock()


@lru_cache(maxsize=1)
def _load_arcface_session() -> tuple[ort.InferenceSession, str, str]:
    """Load the permitted `w600k_r50.onnx` ArcFace session on CPU."""
    settings = get_settings()
    model_path = settings.arcface_model_path

    if not model_path.exists():
        raise VisionInferenceError(
            f"Permitted ArcFace recognition model not found at {model_path}."
        )
    if model_path.name != "w600k_r50.onnx":
        raise VisionInferenceError(
            f"Unauthorized recognition model '{model_path.name}'. Only 'w600k_r50.onnx' is permitted."
        )

    try:
        sess = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        inp = sess.get_inputs()[0]
        out = sess.get_outputs()[0]
    except Exception as exc:
        raise VisionInferenceError(f"Failed to initialize ArcFace ONNX session: {exc}") from exc

    if len(inp.shape) != 4 or list(inp.shape[1:]) != [3, 112, 112]:
        raise VisionInferenceError(
            f"Unexpected ArcFace input tensor shape {inp.shape}; expected [batch, 3, 112, 112]."
        )
    if len(out.shape) != 2 or int(out.shape[1]) != 512:
        raise VisionInferenceError(
            f"Unexpected ArcFace output tensor shape {out.shape}; expected [batch, 512]."
        )

    return sess, inp.name, out.name


def extract_arcface_embedding(preprocessed_nchw: np.ndarray) -> np.ndarray:
    """
    Run `w600k_r50.onnx` on an NCHW float32 (1, 3, 112, 112) tensor normalized in [-1, 1]
    and return an L2-normalized 512-D float32 embedding vector.
    """
    if preprocessed_nchw.shape != (1, 3, 112, 112):
        raise VisionInferenceError(
            f"Invalid tensor shape {preprocessed_nchw.shape}; expected (1, 3, 112, 112)."
        )

    try:
        sess, input_name, output_name = _load_arcface_session()
        with _ONNX_RUN_LOCK:
            raw_out = sess.run([output_name], {input_name: preprocessed_nchw.astype(np.float32)})[0]
    except VisionInferenceError:
        raise
    except Exception as exc:
        raise VisionInferenceError(f"ArcFace ONNX inference failed: {exc}") from exc

    vec = np.asarray(raw_out[0], dtype=np.float32)
    norm = float(np.linalg.norm(vec))
    if not np.isfinite(norm) or norm < 1e-6:
        raise VisionInferenceError("ArcFace produced a degenerate zero/non-finite embedding vector.")
    return (vec / norm).astype(np.float32)


def cosine_similarity(emb_a: np.ndarray | list[float], emb_b: np.ndarray | list[float]) -> float:
    """
    Compute raw cosine similarity in [-1.0, 1.0] between two L2-normalized 512-D embeddings.

    Note: Cosine similarity is an empirical geometric distance score, NOT a calibrated
    probability of identity.
    """
    va = np.asarray(emb_a, dtype=np.float32)
    vb = np.asarray(emb_b, dtype=np.float32)
    na = float(np.linalg.norm(va))
    nb = float(np.linalg.norm(vb))
    if na < 1e-6 or nb < 1e-6:
        return 0.0
    sim = float(np.dot(va, vb) / (na * nb))
    return float(max(-1.0, min(1.0, sim)))
