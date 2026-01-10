import os
import argparse
import pandas as pd
from pathlib import Path
from pymongo import MongoClient, UpdateOne
from pymongo.server_api import ServerApi
from dotenv import load_dotenv
import sys

# Load environment variables
load_dotenv(override=True)

# Field Mappings (from Notebook)
BALANCE_SHEET_FIELDS = [
    ("total_equity", "Equity_Capital"),
    ("reserves", "Reserves"),
    ("borrowings", "Borrowings"),
    ("short_term_debt", "Short_term_Borrowings"),
    ("long_term_debt", "Long_term_Borrowings"),
    ("cwip", "CWIP"),
    ("lease_liabilities", "Lease_Liabilities"),
    ("other_borrowings", "Other_Borrowings"),
    ("trade_payables", "Trade_Payables"),
    ("trade_receivables", "Trade_receivables"),
    ("advance_from_customers", "Advance_from_Customers"),
    ("other_liability_items", "Other_liability_items"),
    ("inventories", "Inventories"),
    ("cash_equivalents", "Cash_Equivalents"),
    ("loans_n_advances", "Loans_n_Advances"),
    ("other_asset_items", "Other_asset_items"),
    ("gross_block", "Gross_Block"),
    ("accumulated_depreciation", "Accumulated_Depreciation"),
    ("investments", "Investments"),
    ("preference_capital", "Preference_Capital"),
    ("total_assets", "Total_Assets"),
    ("intangible_assets", "Intangible_Assets"),
    ("fixed_assets", "Fixed_Assets"),
    ("equity_capital", "Equity_Capital")
]

PL_FIELDS = [
    ("revenue", "Sales"),
    ("operating_profit", "Operating_Profit"),
    ("interest", "Interest"),
    ("depreciation", "Depreciation"),
    ("material_cost", "Material_Cost"),
    ("manufacturing_cost", "Manufacturing_Cost"),
    ("employee_cost", "Employee_Cost"),
    ("other_cost", "Other_Cost"),
    ("depreciation", "Depreciation"),
    ("expenses", "Expenses"),
    ("net_profit", "Net_Profit"),
    ("other_income", "Other_Income"),
    ("profit_before_tax", "Profit_before_tax"),
    ("tax", "Tax")
]

CASHFLOW_FIELDS = [
    ("fixed_assets_purchased", "Fixed_assets_purchased"),
    ("profit_from_operations", "Profit_from_operations"),
    ("working_capital_changes", "Working_capital_changes"),
    ("direct_taxes", "Direct_taxes"),
    ("interest_paid_fin", "Interest_paid_fin"),
    ("cash_from_operating_activity", "Cash_from_Operating_Activity"),
    ("dividends_paid", "Dividends_paid"),
    ("proceeds_from_shares", "Proceeds_from_shares"),
    ("proceeds_from_borrowings", "Proceeds_from_borrowings"),
    ("repayment_of_borrowings", "Repayment_of_borrowings")
]

def get_mongo_client():
    uri = os.getenv("MONGO_URI")
    if not uri:
        # Fallback to constructing from parts if URI not set (legacy support)
        db_user = os.getenv("db_user_name")
        db_pass = os.getenv("db_password")
        if db_user and db_pass:
            uri = f"mongodb+srv://{db_user}:{db_pass}@knk-cluster.nbgbp5h.mongodb.net/?appName=KNk-cluster"
        else:
            raise ValueError("MONGO_URI or MongoDB credentials not found in environment variables.")
    
    return MongoClient(uri, tls=True, server_api=ServerApi(version="1", strict=True, deprecation_errors=True))

def build_bs_projection():
    proj = {
        "_id": 0,
        "company": "$Company_Ticker",
        "year": "$Financial_Year",
    }
    for alias, col in BALANCE_SHEET_FIELDS:
        proj[alias] = f"${col}"
    return proj

def build_pl_projection():
    proj = {"_id": 0}
    for alias, col in PL_FIELDS:
        proj[alias] = f"${col}"
    return proj

def build_cf_projection():
    proj = {"_id": 0}
    for alias, col in CASHFLOW_FIELDS:
        proj[alias] = f"${col}"
    return proj

def process_company_data(ticker_name: str, base_data_dir: str):
    ticker_name = ticker_name.upper().strip()
    print(f"🚀 Processing Data Pipeline for: {ticker_name}")
    
    # Define paths
    # Assuming standard structure: webscraped_Data/{ticker}/financial_tables/
    # If using absolute path from user prompt: C:\Users\gudal\Downloads\finance_agentv2\finance_agentv2\webscraped_Data
    # We allow base_data_dir to pass in 'webscraped_Data'
    
    company_dir = Path(base_data_dir) / ticker_name
    financial_tables_dir = company_dir 
    
    print(f"📂 looking for data in: {financial_tables_dir}")
    
    if not financial_tables_dir.exists():
        # Fallback: sometimes data is directly in company root or 'financial_tables' is case sensitive?
        # The notebook used 'financial_tables'. Let's check.
        if (company_dir).exists():
             # Try direct check in company dir if financial_tables missing (though Scraper structure suggests it's there)
             pass
        else:
            print(f"❌ Directory not found: {company_dir}")
            return

    # Explicitly processing ONLY these 3 files, ignoring all others (e.g. Ratios, Quarterly, etc.)
    target_files = ["Balance_Sheet.csv", "Cash_Flows.csv", "Profit_&_Loss.csv"]
    print(f"🔒 enforcing check: Upserting ONLY {[f for f in target_files]} and ignoring others.")

    csv_files = [
        financial_tables_dir / "Balance_Sheet.csv",
        financial_tables_dir / "Cash_Flows.csv",
        financial_tables_dir / "Profit_&_Loss.csv",
    ]
    
    existing_files = [f for f in csv_files if f.exists()]
    
    if not existing_files:
        print(f"❌ No financial CSV files found in {financial_tables_dir}")
        return

    # Connect to MongoDB
    try:
        client = get_mongo_client()
        db_name = os.getenv("MONGO_DB_NAME", "knk_db")
        db = client[db_name]
        print(f"✅ Connected to MongoDB: {db_name}")
    except Exception as e:
        print(f"❌ MongoDB Connection Failed: {e}")
        return

    # 1. Upsert Raw Data
    for f in existing_files:
        coll_name = f.stem.replace(' ', '_').replace('&', 'and').replace('.', '_')
        if coll_name == "Profit_&_Loss": # Double check replacement
             coll_name = "Profit_and_Loss"
        
        # Standardize collection names based on notebook logic
        if "Profit" in f.stem: coll_name = "Profit_and_Loss"
        if "Balance" in f.stem: coll_name = "Balance_Sheet"
        if "Cash" in f.stem: coll_name = "Cash_Flows"

        print(f"   Processing {f.name} -> {coll_name}...")
        
        try:
            df = pd.read_csv(f)
            # Replace NaN with None
            df = df.where(pd.notnull(df), None)
            records = df.to_dict(orient='records')
            
            if not records:
                print(f"     ⚠️ No records found in {f.name}")
                continue
                
            coll = db[coll_name]
            
            # Ensure Index
            coll.create_index([("Company_Ticker", 1), ("Financial_Year", 1)], name="idx_ticker_year")
            
            # Bulk Upsert
            ops = []
            for doc in records:
                ticker = doc.get("Company_Ticker")
                year = doc.get("Financial_Year")
                if not ticker or not year:
                    continue
                
                ops.append(
                    UpdateOne(
                        {"Company_Ticker": ticker, "Financial_Year": year},
                        {"$set": doc},
                        upsert=True
                    )
                )
            
            if ops:
                res = coll.bulk_write(ops)
                count = res.upserted_count + res.modified_count
                if count > 0:
                     print(f"     ✅ Successfully Upserted/Modified: {count} records")
                else:
                     print(f"     ✅ Data matches MongoDB exactly. already up-to-date (0 changes needed).")
            else:
                print("     ⚠️ No valid records to upsert.")
                
        except Exception as e:
            print(f"     ❌ Failed processing {f.name}: {e}")

    # 2. Run Aggregation Pipeline to Create Final Document
    print("🔄 Running Aggregation Pipeline...")
    
    pipeline = [
        {"$match": {"Company_Ticker": {"$in": [ticker_name]} }},

        # Step 1: Dynamic Balance Sheet Projection
        {"$project": build_bs_projection()},

        # Step 2: Profit & Loss lookup
        {
            "$lookup": {
                "from": "Profit_and_Loss",
                "let": {"ticker": "$company", "year": "$year"},
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {"$eq": ["$Company_Ticker", "$$ticker"]},
                                    {"$eq": ["$Financial_Year", "$$year"]},
                                ]
                            }
                        }
                    },
                    {"$project": build_pl_projection()},
                ],
                "as": "pl",
            }
        },
        {"$unwind": {"path": "$pl", "preserveNullAndEmptyArrays": True}},

        # Step 3: Cash Flow lookup
        {
            "$lookup": {
                "from": "Cash_Flows",
                "let": {"ticker": "$company", "year": "$year"},
                "pipeline": [
                    {
                        "$match": {
                            "$expr": {
                                "$and": [
                                    {"$eq": ["$Company_Ticker", "$$ticker"]},
                                    {"$eq": ["$Financial_Year", "$$year"]},
                                ]
                            }
                        }
                    },
                    {"$project": build_cf_projection()},
                ],
                "as": "cf",
            }
        },
        {"$unwind": {"path": "$cf", "preserveNullAndEmptyArrays": True}},

        # Step 5: Filter ONLY March years (skip Sep/Jun/Dec)
        {"$match": {"year": {"$regex": "^Mar_"}}},

        # Step 6: Group by company
        {
            "$group": {
                "_id": "$company",
                "financial_years": {
                    "$push": {
                        "year": "$year",
                        # We need to manually unpack fields since $merge objects isn't used in original notebook
                        # This unpacking logic in Python is tricky to pass to Mongo directly in one go 
                        # without fully enumerating fields as per the notebook logic.
                        # The notebook uses ** unpacking in Python to create the dict.
                        # We will replicate the aggregation stage construction here.
                    }
                },
            }
        },
        
        # Step 7: Final formatted structure
        {
            "$project": {
                "_id": "$_id",
                "company": "$_id",
                "financial_data": {
                    "financial_years": {"$slice": ["$financial_years", -5]},
                }
            }
        }
    ]

    # Re-construct the $push stage dynamically because it was Python logic in the notebook
    # "financial_years": { "$push": { "year": "$year", ...fields... } }
    push_fields = {"year": "$year"}
    push_fields["ebit"] = "$ebit"
    push_fields["cwip"] = "$cwip"
    
    for alias, _ in BALANCE_SHEET_FIELDS:
        push_fields[alias] = f"${alias}"
    for alias, _ in PL_FIELDS:
        push_fields[alias] = f"$pl.{alias}"
    for alias, _ in CASHFLOW_FIELDS:
        push_fields[alias] = f"$cf.{alias}"
        
    # Dynamically find the $group stage
    try:
        group_stage = next(stage for stage in pipeline if "$group" in stage)
        group_stage["$group"]["financial_years"]["$push"] = push_fields
    except StopIteration:
        print("❌ Error: $group stage not found in pipeline.")
        return
    
    # Execute Pipeline on Balance_Sheet collection (source)
    try:
        results = list(db["Balance_Sheet"].aggregate(pipeline))
        
        if results:
            final_coll_name = os.getenv("MONGO_COLLECTION_NAME", "Final_Output_Table")
            final_coll = db[final_coll_name]
            
            for doc in results:
                # Upsert the final aggregated document which contains the last 5 years
                res = final_coll.replace_one(
                    {"company": doc["company"]},
                    doc,
                    upsert=True
                )
                print(f"✅ Aggregation successfully saved to '{final_coll_name}'")
                print(f"   Matched: {res.matched_count}, Modified: {res.modified_count}, Upserted: {res.upserted_id is not None}")
                
        else:
            print("⚠️ Aggregation returned no results. Check if data exists for March ('Mar_') years.")
            
    except Exception as e:
        print(f"❌ Aggregation Pipeline Failed: {e}")

    # Final Verification
    print("\n🔍 Verification Check:")
    count = db["Balance_Sheet"].count_documents({"Company_Ticker": ticker_name})
    if count > 0:
        print(f"   ✅ Verified: {count} documents found in 'Balance_Sheet' for '{ticker_name}'")
        print(f"      (Note: MongoDB queries are Case-Sensitive. Ensure you search for '{ticker_name}' not '{ticker_name.lower()}')")
    else:
        print(f"   ⚠️ Verification Failed: No documents found for '{ticker_name}' in Balance_Sheet.")


def main():
    parser = argparse.ArgumentParser(description="Process financial data for a company and upload to MongoDB.")
    parser.add_argument("company", help="Company symbol (e.g., WIPRO, TCS)")
    parser.add_argument("--dir", default=None, help="Base directory containing webscraped_Data (default: defined in script)")
    
    args = parser.parse_args()
    
    # Determined default directory relative to script or CWD
    # Default to CWD/webscraped_Data if not provided
    if args.dir:
        base_dir = args.dir
    else:
        # Try finding finance_agentv2/webscraped_Data relative to current location
        cwd = Path.cwd()
        potential_paths = [
            cwd / "webscraped_Data",
            cwd / "finance_agentv2" / "webscraped_Data",
            cwd / ".." / "webscraped_Data"
        ]
        
        base_dir = next((p for p in potential_paths if p.exists()), cwd / "webscraped_Data")
    
    process_company_data(args.company, str(base_dir))

if __name__ == "__main__":
    main()
