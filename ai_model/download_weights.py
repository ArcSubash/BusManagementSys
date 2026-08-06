from pathlib import Path
from ultralytics import YOLO

MODEL_PATH = Path(__file__).resolve().parent / "yolov8n.pt"


def main():
    if MODEL_PATH.exists():
        print(f"Model already exists at {MODEL_PATH}")
        return
    print("Downloading YOLOv8n weights...")
    YOLO(str(MODEL_PATH))
    if MODEL_PATH.exists():
        print(f"Downloaded weights to {MODEL_PATH}")
    else:
        print("Failed to download weights. Please check internet access.")


if __name__ == "__main__":
    main()
