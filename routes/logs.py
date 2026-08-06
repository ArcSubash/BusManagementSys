from flask import Blueprint, jsonify, request
from database.db import get_db

logs_bp = Blueprint("logs", __name__)


@logs_bp.route("/logs", methods=["GET"])
def get_logs():
    db = get_db()
    query = {}
    date = request.args.get("date")
    route = request.args.get("route")
    bus_number = request.args.get("bus_number")

    if date:
        query["date"] = date
    if route:
        query["route"] = route
    if bus_number:
        query["bus_number"] = {"$regex": bus_number, "$options": "i"}

    logs = list(db.detections.find(query).sort("created_at", -1))
    for log in logs:
        log["id"] = str(log.pop("_id"))
    return jsonify(logs), 200
