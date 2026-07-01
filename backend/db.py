import os
import logging
from pymongo import MongoClient
from pymongo.errors import ServerSelectionTimeoutError, ConnectionFailure
import pandas as pd
import chromadb
from dotenv import load_dotenv

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("db_service")

# Load environment variables
load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DATABASE_NAME = os.getenv("DATABASE_NAME", "banking_rag_db")

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EXCEL_PATH = os.path.join(BASE_DIR, "..", "banking_rag_db.xlsx")
CHROMA_PATH = os.path.join(BASE_DIR, "chroma_db")

# In-Memory Cache for Excel data (if MongoDB is down)
excel_cache = {}
is_mongo_connected = False
db = None
mongo_client = None

# Initialize MongoDB Client with short timeout to detect if it's down
try:
    logger.info(f"Attempting to connect to MongoDB at {MONGODB_URI}...")
    mongo_client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=2000)
    # The ping command is cheap and will trigger server selection
    mongo_client.admin.command('ping')
    db = mongo_client[DATABASE_NAME]
    is_mongo_connected = True
    logger.info("Successfully connected to MongoDB.")
except (ServerSelectionTimeoutError, ConnectionFailure) as e:
    logger.warning("MongoDB is not running or unreachable. Falling back to Excel in-memory database.")
    is_mongo_connected = False
except Exception as e:
    logger.error(f"Unexpected error connecting to MongoDB: {e}. Falling back to Excel.")
    is_mongo_connected = False

# Initialize Excel Cache if MongoDB is not available or if explicitly requested
def load_excel_to_cache():
    global excel_cache
    if not os.path.exists(EXCEL_PATH):
        logger.error(f"Excel file not found at {EXCEL_PATH}. Fallback database is empty!")
        return
    
    try:
        logger.info(f"Loading sheet data from {EXCEL_PATH} into memory...")
        xl = pd.ExcelFile(EXCEL_PATH)
        for sheet_name in xl.sheet_names:
            df = pd.read_excel(EXCEL_PATH, sheet_name=sheet_name)
            # Replace NaNs with None so they convert to clean JSON/dict objects
            df = df.where(pd.notnull(df), None)
            excel_cache[sheet_name] = df
        logger.info("Excel data successfully loaded into memory.")
    except Exception as e:
        logger.error(f"Error loading Excel data: {e}")

if not is_mongo_connected:
    load_excel_to_cache()

# Initialize ChromaDB (Local in-process vector store)
logger.info(f"Initializing local ChromaDB at {CHROMA_PATH}...")
os.makedirs(CHROMA_PATH, exist_ok=True)
chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
chroma_collection = chroma_client.get_or_create_collection(name="policy_documents")
logger.info("ChromaDB initialized.")


# Helper queries that transparently route to MongoDB or Excel fallback
def get_customer_profile(customer_id: str) -> dict:
    if is_mongo_connected:
        try:
            return db.customers.find_one({"customer_id": customer_id})
        except Exception as e:
            logger.error(f"MongoDB query failed, trying Excel: {e}")
    
    # Fallback to Excel
    df = excel_cache.get("customers")
    if df is not None:
        match = df[df["customer_id"] == customer_id]
        if not match.empty:
            return match.iloc[0].to_dict()
    return None

def get_account_details(customer_id: str) -> dict:
    if is_mongo_connected:
        try:
            return db.accounts.find_one({"customer_id": customer_id})
        except Exception as e:
            logger.error(f"MongoDB query failed, trying Excel: {e}")
            
    df = excel_cache.get("accounts")
    if df is not None:
        match = df[df["customer_id"] == customer_id]
        if not match.empty:
            return match.iloc[0].to_dict()
    return None

def get_recent_transactions(account_id: str, limit: int = 5) -> list:
    if is_mongo_connected:
        try:
            txns = list(db.transactions.find({"account_id": account_id}).sort("created_at", -1).limit(limit))
            # Format _id ObjectIds to strings
            for t in txns:
                t["_id"] = str(t["_id"])
            return txns
        except Exception as e:
            logger.error(f"MongoDB query failed, trying Excel: {e}")
            
    df = excel_cache.get("transactions")
    if df is not None:
        match = df[df["account_id"] == account_id]
        if not match.empty:
            # Sort by created_at desc (if exists) or just take the last records
            if "created_at" in match.columns:
                match = match.sort_values(by="created_at", ascending=False)
            return match.head(limit).to_dict(orient="records")
    return []

def get_customer_cards(account_id: str) -> list:
    if is_mongo_connected:
        try:
            cards = list(db.cards.find({"account_id": account_id}))
            for c in cards:
                c["_id"] = str(c["_id"])
            return cards
        except Exception as e:
            logger.error(f"MongoDB query failed, trying Excel: {e}")
            
    df = excel_cache.get("cards")
    if df is not None:
        match = df[df["account_id"] == account_id]
        if not match.empty:
            return match.to_dict(orient="records")
    return []

def get_customer_loans(customer_id: str) -> list:
    if is_mongo_connected:
        try:
            loans = list(db.loans.find({"customer_id": customer_id}))
            for l in loans:
                l["_id"] = str(l["_id"])
            return loans
        except Exception as e:
            logger.error(f"MongoDB query failed, trying Excel: {e}")
            
    df = excel_cache.get("loans")
    if df is not None:
        match = df[df["customer_id"] == customer_id]
        if not match.empty:
            return match.to_dict(orient="records")
    return []

def get_first_customer_id() -> str:
    """Returns the first customer_id available to use as default context."""
    if is_mongo_connected:
        try:
            cust = db.customers.find_one({}, {"customer_id": 1})
            if cust:
                return cust["customer_id"]
        except Exception:
            pass
            
    df = excel_cache.get("customers")
    if df is not None and not df.empty:
        return df.iloc[0]["customer_id"]
    return "C00001" # Safe default
