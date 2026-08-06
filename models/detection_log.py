from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class DetectionLog:
    bus_number: str
    date: str
    time: str
    camera_location: str
    detection_confidence: float
    entry_status: str
    detected_text: str
    created_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self):
        return {
            "bus_number": self.bus_number,
            "date": self.date,
            "time": self.time,
            "camera_location": self.camera_location,
            "detection_confidence": self.detection_confidence,
            "entry_status": self.entry_status,
            "detected_text": self.detected_text,
            "created_at": self.created_at,
        }
