from motor.motor_asyncio import AsyncIOMotorClient
import os
from dotenv import load_dotenv
load_dotenv()

# Global client and db variables
client = None
db = None


def get_database():
    global client, db
    if client is None:
        client = AsyncIOMotorClient(os.getenv("MONGO_URI"))
        db = client[os.getenv("MONGO_DB_NAME")]
    return db


def get_chat_sessions_collection():
    return get_database()["chat_sessions"]


def get_chat_messages_collection():
    return get_database()["chat_messages"]


def get_last_opened_chat_collection():
    return get_database()["last_opened_chat"]


# Initialize the database connection
db = get_database()