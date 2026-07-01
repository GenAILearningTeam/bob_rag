import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from dotenv import load_dotenv

load_dotenv()

# Import the compiled LangGraph agent
from graph import run_chatbot
import db

app = FastAPI(
    title="Bank of Baroda RAG Chatbot API",
    description="A LangGraph-powered chatbot that routes queries between structured MongoDB lookups and ChromaDB RAG.",
    version="1.0.0"
)

# Allow requests from the React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Request & Response models
class ChatRequest(BaseModel):
    question: str
    customer_id: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    intent: str
    sources: list[str]

class CustomerProfileResponse(BaseModel):
    customer_id: str
    first_name: str
    last_name: str
    account_number: Optional[str] = None
    account_type: Optional[str] = None
    available_balance: Optional[float] = None
    kyc_status: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None

# --- Routes ---

@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "message": "Bank of Baroda Chatbot API is running."}

@app.get("/api/health", tags=["Health"])
def health():
    return {
        "status": "ok",
        "mongodb_connected": db.is_mongo_connected,
        "excel_fallback_loaded": len(db.excel_cache) > 0
    }

@app.post("/api/chat", response_model=ChatResponse, tags=["Chat"])
def chat(request: ChatRequest):
    """
    Routes the user's question through the LangGraph agent.
    Automatically picks a default customer if customer_id is not supplied.
    """
    customer_id = request.customer_id
    if not customer_id:
        customer_id = db.get_first_customer_id()

    result = run_chatbot(
        question=request.question,
        customer_id=customer_id
    )
    return ChatResponse(
        response=result.get("response", ""),
        intent=result.get("intent", ""),
        sources=result.get("sources", [])
    )

@app.get("/api/customer/{customer_id}", response_model=CustomerProfileResponse, tags=["Customer"])
def get_customer(customer_id: str):
    """
    Returns simplified customer profile data to display in the sidebar.
    """
    profile = db.get_customer_profile(customer_id)
    account = db.get_account_details(customer_id)

    if not profile:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found.")

    return CustomerProfileResponse(
        customer_id=profile.get("customer_id", customer_id),
        first_name=profile.get("first_name", ""),
        last_name=profile.get("last_name", ""),
        account_number=account.get("account_number") if account else None,
        account_type=account.get("type") if account else None,
        available_balance=account.get("available_balance") if account else None,
        kyc_status=profile.get("kyc_status"),
        email=profile.get("email"),
        phone=profile.get("phone")
    )
