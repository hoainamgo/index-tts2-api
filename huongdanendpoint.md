# Hướng dẫn sử dụng IndexTTS2 (TTS từ văn bản)

Tạo giọng nói từ văn bản bằng mô hình **IndexTTS2** (zero-shot TTS với emotion control), gọi từ xa qua API.

## Endpoint công khai

```
https://apitss.ksmart.com.es
```

API key (bắt buộc với mọi route trừ `/health`):

```
ksmart_3xS33jgnnArmLawramxsByHnBmgyQ1w4Z96SdkcLf
```

Gửi key qua header `X-API-Key` hoặc query param `?api_key=`. Thiếu/sai → `401`.

## Các route

| Method | Path | Mô tả | Cần key |
|--------|------|-------|---------|
| GET | `/health` | Kiểm tra trạng thái | Không |
| POST | `/tts` | Tạo giọng nói từ text | Có |
| GET | `/history/{job_id}` | Xem trạng thái job + file kết quả | Có |
| GET | `/view?filename=...` | Tải file WAV | Có |
| GET | `/voices` | Danh sách speaker hỗ trợ | Có |

## Cách gọi nhanh (curl)

```bash
BASE="http://localhost:8000"
KEY="ksmart_3xS33jgnnArmLawramxsByHnBmgyQ1w4Z96SdkcLf"

# 1. Gửi yêu cầu tạo giọng nói
RESP=$(curl -s -X POST "$BASE/tts" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $KEY" \
  -d '{"text":"Xin chào, đây là giọng nói từ IndexTTS2","speaker":"vivian","ref_audio":"/teamspace/studios/this_studio/indexTTS2/indextts/sample_prompt.wav"}')
echo "$RESP"
# {"job_id":"6f03877995fe","status":"processing"}

# 2. Kiểm tra trạng thái job
JOB_ID=$(echo "$RESP" | python3 -c "import sys,json;print(json.load(sys.stdin)['job_id'])")
curl -s "$BASE/history/$JOB_ID" -H "X-API-Key: $KEY"
# {"job_id":"6f03877995fe","status":"finished","file":"6f03877995fe.wav"}

# 3. Tải file WAV kết quả
FILENAME=$(curl -s "$BASE/history/$JOB_ID" -H "X-API-Key: $KEY" \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['file'])")
curl -s "$BASE/view?filename=$FILENAME&api_key=$KEY" -o result.wav
```

## Gọi từ Python

```python
import requests

BASE = "http://localhost:8000"
KEY  = "ksmart_3xS33jgnnArmLawramxsByHnBmgyQ1w4Z96SdkcLf"
H    = {"X-API-Key": KEY}

# Tạo giọng nói
r = requests.post(f"{BASE}/tts", headers=H, json={
    "text": "Xin chào các bạn, đây là giọng nói từ IndexTTS2",
    "speaker": "vivian",
    "ref_audio": "/teamspace/studios/this_studio/indexTTS2/indextts/sample_prompt.wav",
})
job_id = r.json()["job_id"]

# Kiểm tra trạng thái (chờ finish)
import time
while True:
    job = requests.get(f"{BASE}/history/{job_id}", headers=H).json()
    if job["status"] == "finished":
        break
    print(f"Status: {job['status']}, waiting...")
    time.sleep(5)

# Tải file WAV
filename = job.get("file")
if filename:
    audio = requests.get(f"{BASE}/view", headers=H, params={"filename": filename})
    open("result.wav", "wb").write(audio.content)
    print(f"Saved: result.wav ({len(audio.content)} bytes)")
```

## Tham số `POST /tts`

| Trường | Kiểu | Mặc định | Ghi chú |
|--------|------|----------|---------|
| `text` | string | — | **Bắt buộc**. Văn bản cần đọc. |
| `speaker` | string | `vivian` | Xem danh sách qua `GET /voices`. |
| `ref_audio` | string | — | Đường dẫn file WAV mẫu giọng (bắt buộc). Hỗ trợ base64 hoặc file path. |
| `language` | string | `Auto` | `Auto`, `Vietnamese`, `English`, `Chinese`, ... |
| `instruct` | string | `null` | Hướng dẫn kiểu giọng. |
| `emo_audio` | string | `null` | File WAV mẫu emotion (voice clone emotion). |
| `emo_alpha` | float | `1.0` | Mức độ的情感 từ `emo_audio` (0.0–1.0). |
| `emo_vector` | list[float] | `null` | Vector emotion 8 chiều: [喜悦, 愤怒, 悲伤, 恐惧, 厌恶, 低落, 惊喜, 平静]. |
| `use_emo_text` | bool | `false` | Dùng text mô tả emotion (sử dụng Qwen3 model). |
| `emo_text` | string | `null` | Text mô tả emotion (khi `use_emo_text=true`). |
| `use_speed` | bool | `false` | Kiểm soát tốc độ. |
| `target_dur` | float | `null` | Thời lượng mục tiêu (giây, khi `use_speed=true`). |

Speaker hỗ trợ: `vivian, serena, uncle_fu, ryan, aiden, ono_anna, sohee, eric, dylan`.

## Voice clone

Để giọng nói giống một mẫu có sẵn, gửi `ref_audio` (file WAV path hoặc base64):

```json
{
  "text": "Nội dung cần đọc bằng giọng mẫu",
  "ref_audio": "/path/to/reference_voice.wav"
}
```

## Voice emotion control

Kết hợp voice clone với emotion:

```json
{
  "text": "Nội dung cần đọc",
  "ref_audio": "/path/to/voice.wav",
  "emo_audio": "/path/to/emotion_voice.wav",
  "emo_alpha": 0.8
}
```

Hoặc dùng emotion vector (8 chiều):

```json
{
  "text": "Nội dung cần đọc",
  "ref_audio": "/path/to/voice.wav",
  "emo_vector": [0, 1.0, 0, 0, 0, 0, 0, 0]
}
```

Hoặc dùng text mô tả emotion:

```json
{
  "text": "Nội dung cần đọc",
  "ref_audio": "/path/to/voice.wav",
  "use_emo_text": true,
  "emo_text": "một chút buồn"
}
```

## Chạy server cục bộ

```bash
cd /teamspace/studios/this_studio
PORT=8000 \
API_KEY=ksmart_3xS33jgnnArmLawramxsByHnBmgyQ1w4Z96SdkcLf \
python tts_server.py
```

Biến môi trường:
- `PORT` — cổng (mặc định 8000)
- `API_KEY` — khóa API
- `MODEL_DIR` — thư mục checkpoints (mặc định: `indexTTS2/checkpoints`)

Model load lười (lần request đầu tiên). CPU-only, không cần GPU.

## Hiệu suất (CPU)

- Thời gian generate ~100–120 giây cho câu ngắn
- RTF (Real-Time Factor) ~35x
- Sample rate: 22050 Hz, 16-bit mono WAV

## File liên quan

- `tts_server.py` — server FastAPI (IndexTTS2)
- `indexTTS2/` — repo IndexTTS2 cloned
- `indexTTS2/checkpoints/` — model weights (~5.6GB)
- `indexTTS2/indextts/sample_prompt.wav` — file audio mẫu giọng
- `main.py` — runtime config (GPU/T4 detection)
- `result.wav` — file kết quả test

## Cài đặt dependencies

```bash
# torch + torchaudio (CPU)
pip install torch==2.6.0+cpu torchaudio==2.6.0+cpu --index-url https://download.pytorch.org/whl/cpu
pip install torchvision==0.21.0+cpu --index-url https://download.pytorch.org/whl/cpu

# transformers (bắt buộc 4.52.1 cho indexTTS2)
pip install transformers==4.52.1

# numpy (yêu cầu <2)
pip install "numpy>=1.26.2,<2"

# indexTTS2 dependencies
cd indexTTS2 && pip install -r requirements.txt && pip install -e .
```
