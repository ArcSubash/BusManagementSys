from flask import Blueprint, request, jsonify
from database.db import get_db
from datetime import datetime, timedelta

reports_bp = Blueprint("reports", __name__)


def _build_date_filter(period):
    now = datetime.utcnow()
    if period == "daily":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "weekly":
        start = now - timedelta(days=now.weekday())
        start = start.replace(hour=0, minute=0, second=0, microsecond=0)
    elif period == "monthly":
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    else:
        start = None

    return start


@reports_bp.route("/reports", methods=["GET"])
def get_reports():
    db = get_db()
    period = request.args.get("period", "daily")
    start = _build_date_filter(period)

    query = {}
    if start:
        query["created_at"] = {"$gte": start}

    logs = list(db.detections.find(query))
    total = len(logs)
    recognized = sum(1 for log in logs if log.get("entry_status") == "Recognized")
    unknown = total - recognized

    return jsonify({
        "period": period,
        "total_detections": total,
        "recognized_count": recognized,
        "unknown_count": unknown,
        "logs": [
            {
                "bus_number": log.get("bus_number"),
                "date": log.get("date"),
                "time": log.get("time"),
                "camera_location": log.get("camera_location"),
                "detection_confidence": log.get("detection_confidence"),
                "entry_status": log.get("entry_status"),
                "movement_type": log.get("movement_type", "Unknown"),
            }
            for log in logs
        ],
    }), 200
