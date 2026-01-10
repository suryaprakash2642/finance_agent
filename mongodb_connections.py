import os
import pymongo
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def get_mongo_client():
    """Create and return a MongoDB client."""
    mongo_uri = os.getenv("MONGO_URI")
    if not mongo_uri:
        # Fallback for testing or local usage if env var not set, though env var is preferred
        # You should set THIS in your .env file
        print("  ⚠️ MONGO_URI not found in .env, checking for hardcoded fallback...")
        return None
        
    try:
        client = pymongo.MongoClient(mongo_uri)
        # fast check
        client.admin.command('ping')
        return client
    except Exception as e:
        print(f"  ❌ Failed to connect to MongoDB: {e}")
        return None

def get_company_data(company_name: str):
    """
    Fetch company financial data from MongoDB.
    
    Args:
        company_name (str): The name/ID of the company (e.g., "TCS", "BHEL").
        
    Returns:
        dict: The financial data dictionary, or None if not found.
    """
    client = get_mongo_client()
    if not client:
        return None
        
    try:
        db_name = os.getenv("MONGO_DB_NAME", "knk_db")
        collection_name = os.getenv("MONGO_COLLECTION_NAME", "Final_Output_Table")
        
        db = client[db_name]
        collection = db[collection_name]
        
        # Search by _id or company field (case-insensitive search would be better, but exact for now)
        # Try exact match first
        query = {"company": company_name}
        data = collection.find_one(query)
        
        if not data:
            # Try via _id
            data = collection.find_one({"_id": company_name})
            
        if not data:
            # Try case-insensitive search
            data = collection.find_one({"company": {"$regex": f"^{company_name}$", "$options": "i"}})
            
        if data:
            print(f"  ✅ Found data for {company_name} in MongoDB")
            return data
        else:
            print(f"  ❌ Company '{company_name}' not found in MongoDB")
            return None
            
    except Exception as e:
        print(f"  ❌ Error fetching data from MongoDB: {e}")
        return None
    finally:
        client.close()

def save_analysis_report(report_data: dict) -> bool:
    """
    Save the analysis report/output to MongoDB.
    
    Args:
        report_data (dict): Dictionary containing report details (company, content, etc.)
        
    Returns:
        bool: True if successful, False otherwise.
    """
    client = get_mongo_client()
    if not client:
        return False
        
    try:
        db_name = os.getenv("MONGO_DB_NAME", "knk_db")
        # Default output collection is agent_analysis_output
        collection_name = os.getenv("MONGO_OUTPUT_COLLECTION", "agent_analysis_output")
        
        db = client[db_name]
        collection = db[collection_name]
        
        # Upsert based on company name AND analysis type
        # This ensures we have one analysis document per company PER analysis type (e.g., debt, liquidity)
        query = {
            "company": report_data["company"],
            "analysis_type": report_data.get("analysis_type", "debt")
        }
        result = collection.replace_one(query, report_data, upsert=True)
        
        if result.upserted_id:
            print(f"  ✅ Report saved to MongoDB: {db_name}.{collection_name} (New Insert ID: {result.upserted_id})")
        else:
            print(f"  ✅ Report saved to MongoDB: {db_name}.{collection_name} (Updated Existing: {report_data['company']} - {report_data.get('analysis_type', 'debt')})")
            
        return True
            
    except Exception as e:
        print(f"  ❌ Error saving report to MongoDB: {e}")
        return False
    finally:
        client.close()
