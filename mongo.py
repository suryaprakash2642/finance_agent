from motor.motor_asyncio import AsyncIOMotorClient
import os
import asyncio
from dotenv import load_dotenv
load_dotenv()

# Global client variable - will be lazily initialized per event loop
_client = None
_current_loop = None


def get_client():
    """Get or create a MongoDB client for the current event loop."""
    global _client, _current_loop
    
    # Check if we need to create a new client
    # This handles Lambda's event loop changes between invocations
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    
    # If event loop changed or client doesn't exist, create new client
    if _client is None or _current_loop is not loop:
        mongo_uri = os.getenv("MONGO_URI")
        
        if not mongo_uri:
            raise ValueError("MONGO_URI environment variable is not set")
        
        _client = AsyncIOMotorClient(mongo_uri)
        _current_loop = loop
    
    return _client


def get_database():
    """Get the database instance."""
    mongo_db_name = os.getenv("MONGO_DB_NAME")
    
    if not mongo_db_name:
        raise ValueError("MONGO_DB_NAME environment variable is not set")
    
    return get_client()[mongo_db_name]


def get_chat_sessions_collection():
    return get_database()["chat_sessions"]


def get_chat_messages_collection():
    return get_database()["chat_messages"]


def get_last_opened_chat_collection():
    return get_database()["last_opened_chat"]


# Create a db property that lazily gets the database
# This replaces the old `db = get_database()` pattern
class LazyDB:
    """Lazy database accessor that handles event loop changes in Lambda."""
    
    def __getattr__(self, name):
        return getattr(get_database(), name)
    
    def __getitem__(self, name):
        return get_database()[name]


db = LazyDB()