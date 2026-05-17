import os
from pathlib import Path

from pymongo import MongoClient

DEFAULT_MONGODB_URI = "mongodb://localhost:27017/"
MONGODB_URI = os.getenv("MONGODB_URI", DEFAULT_MONGODB_URI)
LOCAL_DB_PATH = Path(__file__).with_name("microfinance_local_db.json")

DATABASE_MODE = "mongo"
DATABASE_NOTE = "Connected to local MongoDB on localhost:27017."
DATABASE_ERROR = ""


def create_mongo_database():
    if not MONGODB_URI:
        raise RuntimeError("MONGODB_URI is not configured.")

    mongo_client = MongoClient(
        MONGODB_URI,
        serverSelectionTimeoutMS=3000,
        connectTimeoutMS=3000,
        socketTimeoutMS=3000,
    )
    mongo_client.admin.command("ping")
    db = mongo_client["microfinance"]

    return {
        "client": mongo_client,
        "borrowers": db["borrowers"],
        "loans": db["loans"],
        "repayments": db["repayments"],
        "users": db["users"],
    }


database = create_mongo_database()


client = database["client"]
borrowers = database["borrowers"]
loans = database["loans"]
repayments = database["repayments"]
users = database["users"]


def get_database_status():
    collections = {
        "borrowers": borrowers,
        "loans": loans,
        "repayments": repayments,
        "users": users,
    }
    counts = {name: collection.count_documents({}) for name, collection in collections.items()}
    return {
        "mode": DATABASE_MODE,
        "note": DATABASE_NOTE,
        "error": DATABASE_ERROR,
        "mongo_uri_configured": bool(MONGODB_URI),
        "local_db_path": str(LOCAL_DB_PATH),
        "counts": counts,
    }
