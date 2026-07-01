import os
import requests
from typing import TypedDict, Dict, Any, List
from langgraph.graph import StateGraph, END
from dotenv import load_dotenv

# Load env variables
load_dotenv()

# Import database services
import db
from google import genai
from google.genai import types
from google.genai.errors import APIError

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Initialize Gemini Client
def get_client():
    if not GEMINI_API_KEY or GEMINI_API_KEY == "YOUR_GEMINI_API_KEY":
        # Returns a client that will error on execution, but avoids crash on import
        return genai.Client(api_key="MOCK_KEY")
    return genai.Client(api_key=GEMINI_API_KEY)

client = get_client()

def generate_text_with_fallback(prompt: str) -> str:
    """Tries Ollama first, falls back to Gemini if it fails."""
    ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    ollama_model = os.getenv("OLLAMA_LLM_MODEL", "llama3")
    
    # Try Ollama
    try:
        url = f"{ollama_host}/api/generate"
        payload = {
            "model": ollama_model,
            "prompt": prompt,
            "stream": False
        }
        response = requests.post(url, json=payload, timeout=5)
        if response.status_code == 200:
            result = response.json()
            return result.get("response", "")
    except Exception as e:
        print(f"Ollama generation failed or unavailable: {e}. Falling back to Gemini...")
        
    # Fallback to Gemini
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    )
    return response.text

def embed_text_with_fallback(text: str) -> list:
    """Tries Ollama first for embeddings, falls back to Gemini if it fails."""
    ollama_host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    ollama_model = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
    
    # Try Ollama
    try:
        url = f"{ollama_host}/api/embeddings"
        payload = {
            "model": ollama_model,
            "prompt": text
        }
        response = requests.post(url, json=payload, timeout=5)
        if response.status_code == 200:
            result = response.json()
            return result.get("embedding", [])
    except Exception as e:
        print(f"Ollama embedding failed or unavailable: {e}. Falling back to Gemini...")
        
    # Fallback to Gemini
    response = client.models.embed_content(
        model="text-embedding-004",
        contents=text
    )
    return response.embeddings[0].values

# Define the State structure
class AgentState(TypedDict):
    question: str
    customer_id: str
    intent: str
    context: str
    response: str
    retrieved_sources: List[str]

# --- Node 1: Router Node ---
def router_node(state: AgentState) -> Dict[str, Any]:
    question = state["question"]
    
    # Prompt the LLM to classify if the user wants customer account info or policy documentation.
    prompt = f"""You are a smart router for a bank's assistant.
Your task is to classify the user's question into one of two intents:
1. 'account_inquiry': Choose this if the question is related to a specific customer's bank details, accounts, transactions, balances, cards, loans, or payment status. Examples: "show my balance", "what is my account type?", "display my transactions", "do I have any loans?", "are my credit cards active?".
2. 'policy_rag': Choose this if the question is general or refers to bank policies, guidelines, interest rate tables, terms and conditions, or document contents. Examples: "what is the policy on check dishonor?", "criteria for inoperative accounts", "how does the bank protect customer data?".

User Question: "{question}"

Response FORMAT: Return ONLY 'account_inquiry' or 'policy_rag' and absolutely nothing else. Do not include quotes or reasoning."""
    
    try:
        response_text = generate_text_with_fallback(prompt)
        intent = response_text.strip().lower()
        if "account" in intent or "inquiry" in intent:
            intent = "account_inquiry"
        else:
            intent = "policy_rag"
    except Exception as e:
        print(f"Error in router node: {e}. Defaulting to policy_rag.")
        intent = "policy_rag"
        
    return {"intent": intent}

# Routing function for conditional edge
def decide_route(state: AgentState) -> str:
    return state["intent"]

# --- Node 2: MongoDB (Structured Query) Node ---
def mongodb_node(state: AgentState) -> Dict[str, Any]:
    customer_id = state.get("customer_id", "C00001")
    question = state["question"].lower()
    
    # Fetch structured data from db.py
    profile = db.get_customer_profile(customer_id)
    if not profile:
        return {"context": f"No customer profile found for ID: {customer_id}"}
        
    account = db.get_account_details(customer_id)
    account_id = account["account_id"] if account else None
    
    transactions = db.get_recent_transactions(account_id) if account_id else []
    cards = db.get_customer_cards(account_id) if account_id else []
    loans = db.get_customer_loans(customer_id)
    
    # Format bank database profile in Markdown
    context_str = f"### Structured Bank Database Context:\n"
    context_str += f"**Customer Info**:\n"
    context_str += f"- Name: {profile.get('first_name', '')} {profile.get('last_name', '')}\n"
    context_str += f"- Phone: {profile.get('phone', '')}\n"
    context_str += f"- Email: {profile.get('email', '')}\n"
    context_str += f"- KYC Status: {profile.get('kyc_status', '')}\n\n"
    
    if account:
        context_str += f"**Account Details**:\n"
        context_str += f"- Account Number: {account.get('account_number', '')}\n"
        context_str += f"- Type: {account.get('type', '')}\n"
        context_str += f"- Status: {account.get('status', '')}\n"
        context_str += f"- Balance: INR {account.get('available_balance', 0.0):,.2f}\n\n"
    else:
        context_str += f"**Account Details**: No active account found.\n\n"
        
    if transactions:
        context_str += f"**Recent Transactions**:\n"
        for t in transactions:
            context_str += f"- {t.get('created_at', '')[:10]} | {t.get('type', '')} | INR {t.get('amount', 0.0):,.2f} | Reference: {t.get('reference', '')} | Status: {t.get('status', '')}\n"
        context_str += "\n"
    else:
        context_str += f"**Recent Transactions**: None found.\n\n"
        
    if cards:
        context_str += f"**Linked Cards**:\n"
        for c in cards:
            context_str += f"- {c.get('type', '')} Card ({c.get('network', '')}) | Limit: INR {c.get('limit', 0.0):,.2f} | Status: {c.get('status', '')}\n"
        context_str += "\n"
        
    if loans:
        context_str += f"**Linked Loans**:\n"
        for l in loans:
            context_str += f"- Loan ID: {l.get('loan_id', '')} | Amount: INR {l.get('amount', 0.0):,.2f} | Interest Rate: {l.get('interest_rate', 0.0)}% | Outstanding: INR {l.get('outstanding', 0.0):,.2f} | Status: {l.get('status', '')}\n"
    
    return {"context": context_str, "retrieved_sources": ["Structured database lookup"]}

# --- Node 3: ChromaDB (Vector RAG) Node ---
def rag_node(state: AgentState) -> Dict[str, Any]:
    question = state["question"]
    
    # 1. Embed the user question
    try:
        query_vector = embed_text_with_fallback(question)
    except Exception as e:
        print(f"Embedding query failed: {e}")
        return {"context": "Could not fetch query embeddings. RAG lookup skipped.", "retrieved_sources": []}
        
    # 2. Search ChromaDB
    try:
        results = db.chroma_collection.query(
            query_embeddings=[query_vector],
            n_results=3
        )
    except Exception as e:
        print(f"ChromaDB query failed: {e}")
        return {"context": "Vector database query failed.", "retrieved_sources": []}
        
    # 3. Format results into context
    context_str = "### Policy PDF Context (Retrieved from policies):\n"
    retrieved_sources = []
    
    if results and results.get("documents") and results["documents"][0]:
        docs = results["documents"][0]
        metas = results["metadatas"][0] if results.get("metadatas") else []
        
        for idx, doc in enumerate(docs):
            meta = metas[idx] if idx < len(metas) else {}
            source_file = meta.get("source_file", "Unknown Document")
            page_num = meta.get("page", "Unknown Page")
            
            context_str += f"\n--- Source: {source_file} (Page {page_num}) ---\n"
            context_str += f"{doc}\n"
            
            source_label = f"{source_file} (p. {page_num})"
            if source_label not in retrieved_sources:
                retrieved_sources.append(source_label)
    else:
        context_str += "No matching chunks found in the policy vector database. Please check if PDFs have been ingested.\n"
        
    return {"context": context_str, "retrieved_sources": retrieved_sources}

# --- Node 4: Generate Node ---
def generate_node(state: AgentState) -> Dict[str, Any]:
    question = state["question"]
    context = state["context"]
    customer_id = state.get("customer_id", "C00001")
    
    prompt = f"""You are a professional customer support chatbot for Bank of Baroda.
Your goal is to answer the customer's question clearly, politely, and helpfully using the provided context.

Context:
{context}

Question: "{question}"
Customer ID Context: {customer_id}

If the context contains structured bank database records (transactions, balances, etc.), answer the query directly using that customer profile. Address the user directly and friendly, using their details (e.g. "Hello CustomerName").
If the context contains policy PDF documents, summarize and explain the policy clearly, highlighting relevant rules or fees.
If the context does not contain sufficient details to answer, politely explain that you couldn't find the details in the policies or the account records, and suggest contacting support.

Answer:"""

    try:
        answer = generate_text_with_fallback(prompt)
    except Exception as e:
        answer = f"I apologize, but I encountered an error generating the answer: {e}. Please ensure your Gemini API Key is configured."
        
    return {"response": answer}

# --- Build LangGraph State Machine ---
workflow = StateGraph(AgentState)

# Add nodes
workflow.add_node("router", router_node)
workflow.add_node("mongodb_query", mongodb_node)
workflow.add_node("rag_query", rag_node)
workflow.add_node("generate", generate_node)

# Add entry point
workflow.set_entry_point("router")

# Add conditional routing edge
workflow.add_conditional_edges(
    "router",
    decide_route,
    {
        "account_inquiry": "mongodb_query",
        "policy_rag": "rag_query"
    }
)

# Connect query nodes to generation
workflow.add_edge("mongodb_query", "generate")
workflow.add_edge("rag_query", "generate")

# Generation connects to END
workflow.add_edge("generate", END)

# Compile
chatbot_agent = workflow.compile()

def run_chatbot(question: str, customer_id: str = "C00001") -> Dict[str, Any]:
    """Runs the chatbot through the state machine and returns a dictionary with the response and sources."""
    initial_state = {
        "question": question,
        "customer_id": customer_id,
        "intent": "",
        "context": "",
        "response": "",
        "retrieved_sources": []
    }
    
    # Run graph
    try:
        final_state = chatbot_agent.invoke(initial_state)
        return {
            "response": final_state.get("response", ""),
            "intent": final_state.get("intent", ""),
            "sources": final_state.get("retrieved_sources", [])
        }
    except Exception as e:
        return {
            "response": f"An error occurred executing the chatbot graph: {e}",
            "intent": "error",
            "sources": []
        }
