from flask import current_app
from pymongo import MongoClient

mongo_client = None
mongo_db = None


def init_db(app):
    global mongo_client, mongo_db
    mongo_client = MongoClient(app.config["MONGO_URI"])
    mongo_db = mongo_client.get_default_database()
    return mongo_db


def get_db():
    if mongo_db is None:
        raise RuntimeError("Database not initialized. Call init_db(app) first.")
    return mongo_db
