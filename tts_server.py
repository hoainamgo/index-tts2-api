"""IndexTTS2 FastAPI server – text-to-speech endpoint.

Run:
    PORT=8000 python tts_server.py

Environment variables:
    PORT        – listen port (default 8000)
    API_KEY     – required for all routes except /health
    MODEL_DIR   – checkpoints directory (default: indexTTS2/checkpoints)
"""

from __future__ import annotations

import os
import sys
import uuid
import time
import base64
import tempfile
import threading
from pathlib import Path
from typing import Optional

import uvicorn
from fastapi import FastAPI, HTTPException, Header, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
PORT = int(os.environ.get("PORT", 8000))
API_KEY = os.environ.get("API_KEY", "")
MODEL_DIR = os.environ.get(
    "MODEL_DIR",
    str(Path(__file__).parent / "indexTTS2" / "checkpoints"),
)
OUTPUT_DIR = Path(__file__).parent / "tts_output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
app = FastAPI(title="IndexTTS2 TTS Server")

# ---------------------------------------------------------------------------
# Job storage
# ---------------------------------------------------------------------------
_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()

# ---------------------------------------------------------------------------
# Lazy model singleton
# ---------------------------------------------------------------------------
_tts_model = None
_model_lock = threading.Lock()


def _get_model():
    global _tts_model
    if _tts_model is not None:
        return _tts_model
    with _model_lock:
        if _tts_model is not None:
            return _tts_model
        print(f"[tts_server] Loading IndexTTS2 from {MODEL_DIR} ...")
        from indextts.infer_indextts2 import IndexTTS2

        _tts_model = IndexTTS2(
            cfg_path=str(Path(MODEL_DIR) / "config.yaml"),
            model_dir=MODEL_DIR,
            is_fp16=False,
            use_cuda_kernel=False,
        )
        print("[tts_server] Model loaded.")
        return _tts_model


# ---------------------------------------------------------------------------
# Auth helper
# ---------------------------------------------------------------------------
def _check_key(x_api_key: Optional[str] = Header(None), api_key: Optional[str] = Query(None)):
    if not API_KEY:
        return
    key = x_api_key or api_key
    if key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1)
    language: str = Field(default="Auto")
    speaker: str = Field(default="vivian")
    instruct: Optional[str] = None
    ref_audio: Optional[str] = None
    ref_text: Optional[str] = None
    emo_audio: Optional[str] = None
    emo_alpha: float = 1.0
    emo_vector: Optional[list[float]] = None
    use_emo_text: bool = False
    emo_text: Optional[str] = None
    use_speed: bool = False
    target_dur: Optional[float] = None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/tts")
async def tts(req: TTSRequest, _key=Header(None, alias="X-API-Key")):
    _check_key(_key, None)
    model = _get_model()

    job_id = uuid.uuid4().hex[:12]
    out_path = str(OUTPUT_DIR / f"{job_id}.wav")

    with _jobs_lock:
        _jobs[job_id] = {"status": "processing", "file": None, "error": None}

    def _run():
        try:
            spk_path = _resolve_audio(req.ref_audio, suffix="ref")
            emo_path = _resolve_audio(req.emo_audio, suffix="emo") if req.emo_audio else None

            kwargs = dict(
                spk_audio_prompt=spk_path,
                text=req.text,
                output_path=out_path,
                verbose=True,
            )
            if emo_path:
                kwargs["emo_audio_prompt"] = emo_path
                kwargs["emo_alpha"] = req.emo_alpha
            if req.emo_vector:
                kwargs["emo_vector"] = req.emo_vector
            if req.use_emo_text:
                kwargs["use_emo_text"] = True
                if req.emo_text:
                    kwargs["emo_text"] = req.emo_text
            if req.use_speed and req.target_dur:
                kwargs["use_speed"] = True
                kwargs["target_dur"] = req.target_dur

            model.infer(**kwargs)

            fname = f"{job_id}.wav"
            with _jobs_lock:
                _jobs[job_id]["status"] = "finished"
                _jobs[job_id]["file"] = fname
        except Exception as exc:
            with _jobs_lock:
                _jobs[job_id]["status"] = "failed"
                _jobs[job_id]["error"] = str(exc)
            print(f"[tts_server] Job {job_id} failed: {exc}")

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()

    return {"job_id": job_id, "status": "processing"}


@app.get("/history/{job_id}")
async def history(job_id: str, _key=Header(None, alias="X-API-Key")):
    _check_key(_key, None)
    with _jobs_lock:
        job = _jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job_id": job_id, **job}


@app.get("/view")
async def view(filename: str = Query(...), api_key: Optional[str] = Query(None), _key=Header(None, alias="X-API-Key")):
    _check_key(_key, api_key)
    fpath = OUTPUT_DIR / filename
    if not fpath.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(fpath), media_type="audio/wav")


@app.get("/voices")
async def voices(_key=Header(None, alias="X-API-Key")):
    _check_key(_key, None)
    return {
        "speakers": [
            "vivian", "serena", "uncle_fu", "ryan", "aiden",
            "ono_anna", "sohee", "eric", "dylan",
        ]
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _resolve_audio(data: str | None, suffix: str) -> str:
    """Accept base64 data, URL, or file path and return a temp file path."""
    if data is None:
        raise ValueError("Audio data is None")
    # If it looks like a file path that exists, use it directly
    if os.path.isfile(data):
        return data
    # Try base64
    try:
        raw = base64.b64decode(data)
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=f".{suffix}.wav")
        tmp.write(raw)
        tmp.close()
        return tmp.name
    except Exception:
        pass
    # Treat as raw path (will fail if not found)
    return data


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=PORT)
