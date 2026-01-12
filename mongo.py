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
        mongo_uri = os.getenv("MONGO_URI")
        
        mongo_db_name = os.getenv("MONGO_DB_NAME")
        
        if not mongo_uri:
            raise ValueError("MONGO_URI environment variable is not set")
        if not mongo_db_name:
            raise ValueError("MONGO_DB_NAME environment variable is not set")
        
        client = AsyncIOMotorClient(mongo_uri)
        db = client[mongo_db_name]
    return db


def get_chat_sessions_collection():
    return get_database()["chat_sessions"]


def get_chat_messages_collection():
    return get_database()["chat_messages"]


def get_last_opened_chat_collection():
    return get_database()["last_opened_chat"]


# Initialize the database connection
db = get_database()