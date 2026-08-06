import bcrypt
from pymongo import MongoClient

MONGO_URI = "mongodb://localhost:27017/bus_management"

admin_user = {
    "username": "admin",
    "password_hash": bcrypt.hashpw("admin123".encode("utf-8"), bcrypt.gensalt()),
    "role": "admin",
    "created_at": None,
}

sample_buses = [
    {
        "bus_number": "KA01AB1234",
        "bus_name": "Express Line",
        "route": "Downtown - Airport",
        "driver_name": "Ravi Sharma",
        "driver_phone": "+91 98765 43210",
        "conductor_name": "Priya Singh",
        "departure_time": "08:00 AM",
        "arrival_time": "10:30 AM",
        "current_status": "On Time",
        "seat_capacity": 52,
        "available_seats": 18,
    },
    {
        "bus_number": "KA02CD5678",
        "bus_name": "Rapid Shuttle",
        "route": "City Center - Station",
        "driver_name": "Anil Kumar",
        "driver_phone": "+91 91234 56789",
        "conductor_name": "Neha Patel",
        "departure_time": "09:15 AM",
        "arrival_time": "11:00 AM",
        "current_status": "Delayed",
        "seat_capacity": 45,
        "available_seats": 12,
    },
]


def main():
    client = MongoClient(MONGO_URI)
    db = client.get_default_database()

    if db.users.find_one({"username": admin_user["username"]}) is None:
        db.users.insert_one({
            "username": admin_user["username"],
            "password_hash": admin_user["password_hash"],
            "role": "admin",
        })
        print("Admin user created: admin / admin123")
    else:
        print("Admin user already exists")

    for bus in sample_buses:
        if db.buses.find_one({"bus_number": bus["bus_number"]}) is None:
            db.buses.insert_one(bus)
            print(f"Inserted sample bus {bus['bus_number']}")
        else:
            print(f"Sample bus {bus['bus_number']} already exists")

    print("Seed data complete.")


if __name__ == "__main__":
    main()
