import os
import sys
import pandas as pd
from pymongo import MongoClient
from pymongo.errors import ServerSelectionTimeoutError, ConnectionFailure
from dotenv import load_dotenv

# Setup path and env variables
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)
load_dotenv(os.path.join(BASE_DIR, ".env"))

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "banking_rag_db")
EXCEL_PATH = os.path.join(BASE_DIR, "..", "banking_rag_db.xlsx")

def main():
    print(f"Loading Excel file from {EXCEL_PATH}...")
    if not os.path.exists(EXCEL_PATH):
        print(f"Error: Excel file not found at {EXCEL_PATH}.")
        sys.exit(1)
        
    try:
        xl = pd.ExcelFile(EXCEL_PATH)
        sheet_names = xl.sheet_names
        print(f"Discovered sheets: {sheet_names}")
    except Exception as e:
        print(f"Error reading Excel file: {e}")
        sys.exit(1)

    print(f"Connecting to MongoDB at {MONGODB_URI}...")
    try:
        client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=3000)
        client.admin.command('ping')
        db = client[DATABASE_NAME]
        print("Connected to MongoDB successfully!")
    except (ServerSelectionTimeoutError, ConnectionFailure) as e:
        print("\n" + "="*80)
        print("ERROR: Could not connect to MongoDB!")
        print("MongoDB is not installed or not running on your machine.")
        print(f"Connection URI tried: {MONGODB_URI}")
        print("\nPlease follow the MongoDB installation instructions in walkthrough.md.")
        print("Once installed and running, run this script again to seed the database.")
        print("="*80 + "\n")
        sys.exit(1)

    for sheet_name in sheet_names:
        print(f"\nProcessing sheet: '{sheet_name}'...")
        try:
            df = pd.read_excel(EXCEL_PATH, sheet_name=sheet_name)
            # Replace NaN with None for clean Mongo doc structure
            df = df.where(pd.notnull(df), None)
            records = df.to_dict(orient="records")
            
            # Collection name matches sheet name
            collection = db[sheet_name]
            
            # Clear existing data
            print(f"  Clearing existing collection '{sheet_name}' in MongoDB...")
            collection.drop()
            
            if records:
                print(f"  Inserting {len(records)} records into '{sheet_name}'...")
                collection.insert_many(records)
                print(f"  Successfully seeded '{sheet_name}' collection.")
            else:
                print(f"  Sheet '{sheet_name}' has no records. Skipping insertion.")
        except Exception as e:
            print(f"  Error processing sheet '{sheet_name}': {e}")

    print("\nDatabase seeding completed successfully!")

if __name__ == "__main__":
    main()
