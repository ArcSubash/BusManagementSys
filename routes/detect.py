import base64
from flask import Blueprint, request, jsonify
from pathlib import Path
from database.db import get_db
from datetime import datetime, timedelta, timezone

def _get_ist():
    # IST is UTC + 5:30
    return datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=5, minutes=30)

detect_bp = Blueprint("detect", __name__)

def _load_optional(name):
    try:
        return __import__(name)
    except Exception:
        return None

cv2 = _load_optional("cv2")
np = _load_optional("numpy")
easyocr = _load_optional("easyocr")
ultralytics = _load_optional("ultralytics")
YOLO = getattr(ultralytics, "YOLO", None) if ultralytics else None

# Model will be initialized on demand if available
model = None
reader = None
model_path = Path(__file__).resolve().parent.parent / "ai_model" / "yolov8n.pt"


import re

def _extract_all_texts(image):
    if reader is None:
        return []
    # Only allow uppercase letters and numbers to reduce OCR noise
    results = reader.readtext(image, allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
    if not results:
        return []
    
    texts = []
    for (bbox, text, prob) in results:
        texts.append({"text": text, "confidence": prob, "bbox": bbox})
    return texts


def _decode_image(image_base64):
    if np is None or cv2 is None:
        return None
    original_b64 = image_base64[:100] if len(image_base64) > 100 else image_base64
    print(f"[DEBUG] Raw base64 start: {original_b64}...")
    print(f"[DEBUG] Has comma: {',' in image_base64}")
    
    if "," in image_base64:
        # Data URL format: "data:image/png;base64,<base64_data>"
        parts = image_base64.split(",", 1)
        print(f"[DEBUG] Split result: {len(parts)} parts")
        if len(parts) == 2:
            image_base64 = parts[1]
        else:
            print(f"[ERROR] Expected 2 parts from split, got {len(parts)}")
            return None
    
    try:
        print(f"[DEBUG] Attempting base64 decode, length: {len(image_base64)}")
        image_bytes = base64.b64decode(image_base64)
        print(f"[DEBUG] Decoded to {len(image_bytes)} bytes")
        
        image_np = np.frombuffer(image_bytes, dtype=np.uint8)
        decoded = cv2.imdecode(image_np, cv2.IMREAD_COLOR)
        
        if decoded is None:
            print(f"[ERROR] cv2.imdecode returned None")
            return None
        
        print(f"[DEBUG] Image decoded successfully: {decoded.shape}")
        return decoded
    except Exception as e:
        print(f"[ERROR] Failed to decode image: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
        return None


@detect_bp.route("/detect", methods=["POST"])
def detect_plate():
    payload = request.json or {}
    image_data = payload.get("image_base64")
    camera_location = payload.get("camera_location", "Main Gate")

    if not image_data:
        return jsonify({"error": "image_base64 is required"}), 400

    image = _decode_image(image_data)
    if image is None:
        return jsonify({"error": "Invalid image payload"}), 400
        
    return _process_detection(image, camera_location)

def _process_detection(image, camera_location):
    db = get_db()
    # Ensure AI dependencies are available
    if YOLO is None or easyocr is None or cv2 is None or np is None:
        return jsonify({"error": "AI dependencies not installed. Install packages from requirements.txt and download weights."}), 503

    # Initialize model and reader lazily
    global model, reader
    try:
        if model is None:
            model = YOLO(str(model_path))
        if reader is None:
            reader = easyocr.Reader(["en"], gpu=False)
    except Exception as e:
        return jsonify({"error": f"Failed to initialize AI model: {e}"}), 500

    # Revert to 640 and remove class restriction so we can detect loose plates
    results = model(image, imgsz=640, conf=0.25)
    detections = []
    texts_found = []

    for r in results:
        for box in r.boxes:
            coords = box.xyxy[0].cpu().numpy().astype(int)
            x1, y1, x2, y2 = coords.tolist()
            x1, y1 = max(0, x1), max(0, y1)
            x2, y2 = min(image.shape[1], x2), min(image.shape[0], y2)
            cropped = image[y1:y2, x1:x2]
            if cropped.size == 0:
                continue
            
            res = _extract_all_texts(cropped)
            for item in res:
                texts_found.append(item)
                detections.append({"text": item["text"], "confidence": float(item["confidence"]), "bbox": [x1, y1, x2, y2]})

    # FAST FALLBACK: If YOLO finds no vehicles, scan the center of the image at 50% scale
    # This prevents EasyOCR from scanning noisy backgrounds (like shirts/curtains) which takes 20 seconds!
    # FAST FALLBACK: Crop the center 50% of the ORIGINAL high-resolution image
    # This keeps the image sharp but reduces the OCR processing area by 75%, making it fast!
    h, w = image.shape[:2]
    cy1, cy2 = int(h * 0.25), int(h * 0.75)
    cx1, cx2 = int(w * 0.25), int(w * 0.75)
    crop_img = image[cy1:cy2, cx1:cx2]
    
    res = _extract_all_texts(crop_img)
    for item in res:
        # Scale bounding boxes back up to original coordinates
        new_bbox = []
        for pt in item["bbox"]:
            new_bbox.append([pt[0] + cx1, pt[1] + cy1])
        item["bbox"] = new_bbox
        
    texts_found.extend(res)
    
    print(f"[DEBUG] Total texts found by OCR (Fast Fallback): {texts_found}", flush=True)
    if cv2 is not None:
        cv2.imwrite("debug_last_frame.jpg", image)
        
    plate_text = None
    plate_confidence = 0.0
    matched_bus = None
    
    # Filter out common UI texts if it captured the screen
    blacklist = ["waiting for camera", "waiting", "camera"]
    
    import difflib

    # Fetch all buses once to perform fuzzy matching
    all_buses = list(db.buses.find())
    bus_numbers = [b["bus_number"].upper() for b in all_buses if "bus_number" in b]
    
    # Try to find a text that matches a bus in our DB
    for item in sorted(texts_found, key=lambda x: x["confidence"], reverse=True):
        raw_text = item["text"]
        if raw_text.lower().strip() in blacklist:
            continue
            
        clean_text = re.sub(r'[^A-Za-z0-9]', '', raw_text).upper()
        if len(clean_text) < 3:
            continue
            
        # 1. Exact or substring match
        bus = next((b for b in all_buses if clean_text in b.get("bus_number", "").upper()), None)
        
        # 2. Fuzzy match (tolerates OCR mistakes like 'Z' instead of '2')
        if not bus and bus_numbers:
            matches = difflib.get_close_matches(clean_text, bus_numbers, n=1, cutoff=0.85)
            if matches:
                matched_num = matches[0]
                bus = next((b for b in all_buses if b.get("bus_number", "").upper() == matched_num), None)

        if bus:
            matched_bus = bus
            # Auto-correct the OCR text to the actual DB bus number to "make it work well"
            plate_text = bus.get("bus_number", raw_text)
            plate_confidence = float(item["confidence"])
            break
            
    # If no DB match, pick the highest confidence one that isn't blacklisted
    if not plate_text and texts_found:
        valid = [t for t in texts_found if len(re.sub(r'[^A-Za-z0-9]', '', t["text"])) >= 3 and t["text"].lower().strip() not in blacklist]
        if valid:
            best = max(valid, key=lambda x: x["confidence"])
            plate_text = best["text"]
            plate_confidence = float(best["confidence"])

    if not plate_text:
        return jsonify({"error": "No license plate detected"}), 404

    bus = matched_bus or db.buses.find_one({"bus_number": {"$regex": plate_text, "$options": "i"}})
    status = "Unknown"
    route = ""
    bus_info = None
    if bus:
        status = "Recognized"
        route = bus.get("route", "")
        bus_info = {
            "id": str(bus["_id"]),
            "bus_number": bus["bus_number"],
            "bus_name": bus["bus_name"],
            "route": bus["route"],
            "driver_name": bus["driver_name"],
            "driver_phone": bus["driver_phone"],
            "conductor_name": bus["conductor_name"],
            "departure_time": bus["departure_time"],
            "arrival_time": bus["arrival_time"],
            "current_status": bus["current_status"],
            "seat_capacity": bus["seat_capacity"],
            "available_seats": bus["available_seats"],
        }

    movement_type = "Unknown"
    skip_logging = False
    if status == "Recognized":
        # Find last detection for this bus globally (not just today)
        last_detection = db.detections.find_one(
            {"bus_number": plate_text, "entry_status": "Recognized"},
            sort=[("created_at", -1)]
        )
        
        if last_detection and (_get_ist() - last_detection["created_at"]).total_seconds() < 30:
            # Cooldown active, do not toggle state or log again
            movement_type = last_detection.get("movement_type", "Unknown")
            skip_logging = True
        elif not last_detection or last_detection.get("movement_type") == "Exit":
            movement_type = "Entry"
            db.buses.update_one({"_id": bus["_id"]}, {"$set": {"current_status": "Inside Campus"}})
            if bus_info:
                bus_info["current_status"] = "Inside Campus"
        else:
            movement_type = "Exit"
            db.buses.update_one({"_id": bus["_id"]}, {"$set": {"current_status": "Outside Campus"}})
            if bus_info:
                bus_info["current_status"] = "Outside Campus"

    if not skip_logging:
        detection_doc = {
            "bus_number": plate_text,
            "route": route,
            "date": _get_ist().strftime("%Y-%m-%d"),
            "time": _get_ist().strftime("%H:%M:%S"),
            "camera_location": camera_location,
            "detection_confidence": plate_confidence,
            "entry_status": status,
            "movement_type": movement_type,
            "detected_text": plate_text,
            "created_at": _get_ist(),
        }
        db.detections.insert_one(detection_doc)

    return jsonify({
        "bus": bus_info,
        "detected_text": plate_text,
        "confidence": plate_confidence,
        "status": status,
        "movement_type": movement_type,
        "detections": detections,
    }), 200

from flask import Response
import time
import threading

camera = None
current_frame = None
camera_lock = threading.Lock()
camera_thread = None

def _camera_worker():
    global camera, current_frame
    if cv2 is None:
        print("[DEBUG] cv2 is None!")
        return
        
    print("[DEBUG] Camera worker thread starting...", flush=True)
    
    # Let OpenCV choose the default backend (usually MSMF on Windows) which might fix the static issue
    cam = cv2.VideoCapture(0)
    
    if not cam.isOpened():
        print("[DEBUG] Failed to open camera 0 with default backend, falling back to DSHOW...", flush=True)
        cam = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        
    camera = cam
    print("[DEBUG] Camera opened successfully!", flush=True)
    fail_count = 0
    while True:
        success, frame = cam.read()
        if success:
            fail_count = 0
            with camera_lock:
                current_frame = frame.copy()
        else:
            fail_count += 1
            if fail_count > 5:
                # If we've missed 5 frames, blank out the stream so user sees fallback text
                with camera_lock:
                    current_frame = None
            if fail_count > 30:
                print("[DEBUG] Camera failed 30 times, reconnecting...", flush=True)
                cam.release()
                time.sleep(1)
                
                # Re-initialize
                cam = cv2.VideoCapture(0, cv2.CAP_DSHOW)
                cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                if not cam.isOpened():
                    cam = cv2.VideoCapture(0)
                    
                camera = cam
                fail_count = 0
                
        time.sleep(0.03)

def start_camera_thread():
    global camera_thread
    if camera_thread is None:
        camera_thread = threading.Thread(target=_camera_worker, daemon=True)
        camera_thread.start()

start_camera_thread()

def generate_frames():
    print("[DEBUG] generate_frames() called by Flask!", flush=True)
    global current_frame
    
    if cv2 is None or np is None:
        print("[ERROR] OpenCV or Numpy not available!", flush=True)
        # Yield a minimal broken image or nothing
        while True:
            yield (b'--frame\r\n'
                   b'Content-Type: text/plain\r\n\r\n' + b'Camera unavailable' + b'\r\n')
            time.sleep(1)
            
    assert cv2 is not None and np is not None
            
    # Create a dummy image (black with text) in case camera fails
    dummy = np.zeros((480, 640, 3), dtype=np.uint8)
    cv2.putText(dummy, "Waiting for camera...", (150, 240), cv2.FONT_HERSHEY_SIMPLEX, 1, (255,255,255), 2)
    ret, dummy_buffer = cv2.imencode('.jpg', dummy)
    dummy_bytes = dummy_buffer.tobytes()
    
    while True:
        frame = None
        with camera_lock:
            if current_frame is not None:
                frame = current_frame.copy()
                
        if frame is not None:
            ret, buffer = cv2.imencode('.jpg', frame)
            if ret:
                frame_bytes = buffer.tobytes()
                print("[DEBUG] Yielding camera frame", flush=True)
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            else:
                print("[DEBUG] cv2.imencode failed!", flush=True)
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + dummy_bytes + b'\r\n')
        else:
            print("[DEBUG] Yielding dummy frame", flush=True)
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + dummy_bytes + b'\r\n')
                   
        time.sleep(0.05)

@detect_bp.route("/video_feed")
def video_feed():
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

def simple_stream():
    yield b"Hello"
    time.sleep(1)
    yield b"World"

@detect_bp.route("/test_stream")
def test_stream():
    return Response(simple_stream(), mimetype="text/plain")

@detect_bp.route("/detect_backend", methods=["POST"])
def detect_backend():
    global current_frame
    frame = None
    with camera_lock:
        if current_frame is not None:
            frame = current_frame.copy()
            
    if frame is None:
        return jsonify({"error": "Camera not available or no frame captured yet"}), 500
    
    camera_location = request.json.get("camera_location", "Backend Camera") if request.json else "Backend Camera"
    
    return _process_detection(frame, camera_location)
