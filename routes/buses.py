from flask import Blueprint, request, jsonify
from bson import ObjectId
from database.db import get_db
from models.bus import serialize_bus

buses_bp = Blueprint("buses", __name__)


@buses_bp.route("/buses", methods=["GET"])
def get_buses():
    db = get_db()
    buses = list(db.buses.find())
    return jsonify([serialize_bus(bus) for bus in buses]), 200


@buses_bp.route("/buses", methods=["POST"])
def create_bus():
    db = get_db()
    payload = request.json or {}
    required = [
        "bus_number",
        "bus_name",
        "route",
        "driver_name",
        "driver_phone",
        "conductor_name",
        "departure_time",
        "arrival_time",
        "current_status",
        "seat_capacity",
        "available_seats",
    ]
    missing = [field for field in required if field not in payload]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    bus = {
        "bus_number": payload["bus_number"],
        "bus_name": payload["bus_name"],
        "route": payload["route"],
        "driver_name": payload["driver_name"],
        "driver_phone": payload["driver_phone"],
        "conductor_name": payload["conductor_name"],
        "departure_time": payload["departure_time"],
        "arrival_time": payload["arrival_time"],
        "current_status": payload["current_status"],
        "seat_capacity": payload["seat_capacity"],
        "available_seats": payload["available_seats"],
    }
    result = db.buses.insert_one(bus)
    bus["id"] = str(result.inserted_id)
    return jsonify(bus), 201


@buses_bp.route("/buses/<bus_id>", methods=["PUT"])
def update_bus(bus_id):
    db = get_db()
    payload = request.json or {}
    if not ObjectId.is_valid(bus_id):
        return jsonify({"error": "Invalid bus ID"}), 400

    updated = db.buses.update_one({"_id": ObjectId(bus_id)}, {"$set": payload})
    if updated.matched_count == 0:
        return jsonify({"error": "Bus not found"}), 404

    bus = db.buses.find_one({"_id": ObjectId(bus_id)})
    return jsonify(serialize_bus(bus)), 200


@buses_bp.route("/buses/<bus_id>", methods=["DELETE"])
def delete_bus(bus_id):
    db = get_db()
    if not ObjectId.is_valid(bus_id):
        return jsonify({"error": "Invalid bus ID"}), 400

    deleted = db.buses.delete_one({"_id": ObjectId(bus_id)})
    if deleted.deleted_count == 0:
        return jsonify({"error": "Bus not found"}), 404

    return jsonify({"message": "Bus deleted successfully"}), 200
