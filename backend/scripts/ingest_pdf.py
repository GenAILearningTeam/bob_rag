import os
import sys
import requests
import glob
from pypdf import PdfReader
from dotenv import load_dotenv
from langchain_text_splitters import RecursiveCharacterTextSplitter

# Setup path and env variables
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)
load_dotenv(os.path.join(BASE_DIR, ".env"))

# Import database and Chroma configuration
from db import chroma_collection

# Import Google GenAI SDK
from google import genai
from google.genai.errors import APIError

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
PDF_DIR = os.path.join(BASE_DIR, "..", "recent_bob_documents")

def get_gemini_client():
    if not GEMINI_API_KEY or GEMINI_API_KEY == "YOUR_GEMINI_API_KEY":
        print("\n" + "="*80)
        print("ERROR: Gemini API Key is missing!")
        print("Please configure your GEMINI_API_KEY in backend/.env to run embeddings.")
        print("="*80 + "\n")
        return None
    return genai.Client(api_key=GEMINI_API_KEY)

def extract_text_from_pdf(pdf_path: str) -> list:
    """Extracts text page-by-page from the PDF, returning a list of dicts with text and page."""
    pages_data = []
    try:
        reader = PdfReader(pdf_path)
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text and text.strip():
                pages_data.append({
                    "text": text.strip(),
                    "page": i + 1
                })
    except Exception as e:
        print(f"  Error reading PDF {pdf_path}: {e}")
    return pages_data

def embed_text(client, text: str) -> list:
    """Calls Ollama or Gemini API to generate embeddings for a text string."""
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
        print(f"  Ollama embedding failed or unavailable: {e}. Falling back to Gemini...")

    # Fallback to Gemini
    try:
        response = client.models.embed_content(
            model="text-embedding-004",
            contents=text
        )
        return response.embeddings[0].values
    except APIError as e:
        print(f"  Gemini API error during embedding: {e}")
        return None
    except Exception as e:
        print(f"  Unexpected error during embedding: {e}")
        return None

def main():
    client = get_gemini_client()
    if not client:
        sys.exit(1)

    print(f"Searching for PDF files in {PDF_DIR}...")
    pdf_files = glob.glob(os.path.join(PDF_DIR, "*.pdf"))
    print(f"Found {len(pdf_files)} PDF files.")

    if not pdf_files:
        print("No PDF files to ingest. Exiting.")
        return

    # Text Splitter settings
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )

    # Ingest only a subset for demonstration/seeding first if there are too many, 
    # but let's allow running it sequentially. To avoid hitting rate limits, 
    # let's process the first 5 policies or let the user know they can process all.
    max_files = 10  # Let's default limit to 10 files to run quickly, but can be configured
    print(f"Limiting ingestion to first {max_files} files to prevent rate limit issues.")
    
    for pdf_path in pdf_files[:max_files]:
        file_name = os.path.basename(pdf_path)
        print(f"\nIngesting file: {file_name}...")
        
        # Check if already ingested in ChromaDB metadata
        existing = chroma_collection.get(where={"source_file": file_name})
        if existing and existing.get("ids"):
            print(f"  File {file_name} already ingested (found {len(existing['ids'])} chunks in ChromaDB). Skipping.")
            continue

        pages = extract_text_from_pdf(pdf_path)
        if not pages:
            print(f"  No extractable text found in {file_name}. Skipping.")
            continue
            
        print(f"  Extracted text from {len(pages)} pages. Splitting into chunks...")
        
        # Split text page by page to preserve page metadata
        chunks_to_insert = []
        for page_data in pages:
            page_text = page_data["text"]
            page_num = page_data["page"]
            
            page_chunks = text_splitter.split_text(page_text)
            for j, chunk_text in enumerate(page_chunks):
                chunks_to_insert.append({
                    "text": chunk_text,
                    "page": page_num,
                    "chunk_idx": j
                })
        
        print(f"  Generated {len(chunks_to_insert)} total chunks. Generating embeddings...")
        
        # Generate embeddings and add to collection
        ids = []
        embeddings = []
        documents = []
        metadatas = []
        
        for idx, chunk in enumerate(chunks_to_insert):
            # Show progress
            if (idx + 1) % 10 == 0 or idx == len(chunks_to_insert) - 1:
                print(f"    Embedding chunk {idx + 1}/{len(chunks_to_insert)}...")
                
            vector = embed_text(client, chunk["text"])
            if not vector:
                print("    Skipping chunk due to embedding failure.")
                continue
                
            chunk_id = f"{file_name}_p{chunk['page']}_c{chunk['chunk_idx']}"
            ids.append(chunk_id)
            embeddings.append(vector)
            documents.append(chunk["text"])
            metadatas.append({
                "source_file": file_name,
                "page": chunk["page"]
            })
            
        if ids:
            print(f"  Adding {len(ids)} vectors to ChromaDB collection...")
            chroma_collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas
            )
            print(f"  Successfully ingested {file_name} into ChromaDB.")
        else:
            print(f"  No chunks could be successfully embedded for {file_name}.")
            
    print("\nIngestion process completed successfully!")

if __name__ == "__main__":
    main()
