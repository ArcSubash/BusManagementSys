from dataclasses import dataclass, field
from datetime import datetime
from bson import ObjectId


@dataclass
class Bus:
    bus_number: str
    bus_name: str
    route: str
    driver_name: str
    driver_phone: str
    conductor_name: str
    departure_time: str
    arrival_time: str
    current_status: str
    seat_capacity: int
    available_seats: int
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self):
        return {
            "bus_number": self.bus_number,
            "bus_name": self.bus_name,
            "route": self.route,
            "driver_name": self.driver_name,
            "driver_phone": self.driver_phone,
            "conductor_name": self.conductor_name,
            "departure_time": self.departure_time,
            "arrival_time": self.arrival_time,
            "current_status": self.current_status,
            "seat_capacity": self.seat_capacity,
            "available_seats": self.available_seats,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


def serialize_bus(bus_doc):
    bus_doc["id"] = str(bus_doc.pop("_id"))
    return bus_doc
