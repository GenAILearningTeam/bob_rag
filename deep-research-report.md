# Executive Summary  
We propose a comprehensive pipeline to gather all publicly available Bank of Baroda (BoB) policies, circulars, and related documents.  Key official sources include BoB’s website (Investor Relations, policy pages, press releases, announcements, SEBI disclosures, Basel III disclosures, etc.) and regulator sites (RBI press releases and circulars mentioning BoB, SEBI orders, IBA notices).  A prioritized crawl strategy uses robots.txt and sitemaps (if available), careful rate limits, and pagination handling.  We will download PDFs, validate them (checksums), and extract text using tools like PDFMiner/Tika plus OCR for scanned pages.  Metadata (title, date, author, type, language, URL, version) is normalized for each document.  Text is chunked (e.g. ~512–1024 tokens with ~10–20% overlap to avoid split sentences) or semantic splitting.  We recommend embeddings via a modern model (e.g. OpenAI’s Ada-002 or a strong open-source model like *all-MiniLM-L6-v2*) and storing vectors in a suitable database.  Options include **pgvector** (PostgreSQL extension, easy if <100M vectors), **Pinecone** (fully managed, zero ops), **ChromaDB** (open-source, good for prototyping), **Weaviate** (supports hybrid text+embedding search).  Each has trade-offs (scalability, ease of use, cost).  

We propose a database schema with tables such as **Documents**, **DocumentVersions**, **DocumentChunks**, **SourceTracking**, **LegalDisclaimer**, and **Provenance** (see below), with appropriate foreign keys.  Compliance considerations include respecting copyright and robots.txt, redacting any PII, and logging crawl activity (timestamps, URLs, checksums, etc.).  We suggest querying Google with dorks (e.g. `site:bankofbaroda.bank.in filetype:pdf policy OR circular`) and regulator sites (e.g. `site:rbi.org.in "Bank of Baroda"`) to find additional materials.  Sample Python pseudocode (requests + BeautifulSoup + wget) is provided for crawling and downloading, along with text extraction and embedding pseudocode.  Finally, we present a mermaid Gantt chart estimating effort (weeks) for crawling, extraction, embedding, and indexing, and an example metadata table with sample rows for extracted documents.  We prioritize official, English-language sources.  

## 1. Official Sources (Bank of Baroda and Regulators)  
- **Bank of Baroda website:** Key sections to crawl include:  
  - **Policies/Documents page:** BoB publishes policy PDFs (e.g. *ESG Policy*, *Fair Practices Code*, etc.) on the “Customer Support → Policy Documents” page.  
  - **Press Releases:** The “Media → Press Releases” page lists current and archived press releases (with PDF links).  
  - **Announcements:** The “Media → Announcements” (and its **Archives** page) have notices and circulars (PDFs).  
  - **Annual/Financial Reports:** The “Shareholders’ Corner” under **Annual Reports** and **Financial Results** provides PDFs of financial statements for each year.  
  - **SEBI Disclosures:** Under “Shareholders’ Corner → Disclosures under SEBI (Listing) Regulations” there are filings (AGM notices, financial results under LODR, etc.).  
  - **Basel III Disclosures:** The “Disclosures under Basel III” page lists required regulatory disclosures (if any).  
  - **Investor Relations:** Other IR pages (newsletters, presentations) may contain useful info.  

- **Reserve Bank of India (RBI):** Relevant RBI pages include press releases and circulars mentioning BoB.  Notably, RBI published a **Press Release (30 Mar 2019)** on the merger of Vijaya/Dena Banks with BoB, and another **Press Release (20 Nov 2019)** imposing penalties on BoB.  We should crawl RBI’s press archives and circulars (by searching BoB on rbi.org.in) to find orders or guidelines affecting BoB.  

- **SEBI (and Stock Exchanges):** Since BoB is listed, SEBI orders and LODR filings matter.  SEBI’s website contains **SAT/SEBI Orders** involving BoB (e.g. Securities Appellate Tribunal orders from 2000).  BoB’s own site has the LODR disclosures (Annual Report link, etc.).  

- **Indian Banks’ Association (IBA):** IBA’s site may mention BoB (e.g. awards, conference participation).  For completeness, we note IBA announcements (but primary focus is on BoB’s own and regulators’ documents).  

- **Other regulators:** BoB being a bank implies limited direct SEBI/IRDA issues, but check if MoF/DFS (Ministry of Finance, Department of Financial Services) posts any notices (e.g. capital infusion) or if RBI circulars (master directions) mention BoB by name.  

## 2. Crawl Strategy  
- **Discovery:** Start from known sections (see above) and follow links.  Check for **sitemap.xml** (e.g. `https://bankofbaroda.bank.in/sitemap.xml`) and **robots.txt**.  For example, we find BoB’s main India site is `bankofbaroda.bank.in`; a robots.txt may be at `bankofbaroda.bank.in/robots.txt`.  (If a site allows crawling publicly posted reports, proceed; if disallowed, respect rules.)  In practice, Bank sites typically allow bots on public info.  As a legal example, courts have held that scraping *public* website data (no login) is generally not unauthorized, but we will still obey robots.txt and terms of use.  
- **Crawl depth and scope:** Crawl hierarchically: first the main IR/media pages, then follow pagination (e.g. “Load More” links on Annual Reports, Archives).  Set reasonable **rate limits** (e.g. 1 request/second or as allowed) to avoid overloading.  Use exponential backoff on errors.  For linked PDFs, use a downloader (e.g. `wget`) with retries.  If any section requires login/paywall (unlikely for bank IR pages), note it and skip.  
- **robots/sitemaps:** Example: Google’s guide advises declaring sitemap in robots.txt.  Whether BoB has one, check robots.txt.  Even if absent, scanning the HTML for links and following them should find all content, including archives (many were loaded via “Load More” on IR pages).  
- **Pagination:** Some pages (e.g. Annual Reports) use “Load More” (see [72] “Load More”).  We need to capture the “Load More” action (often via a web API or by incrementing page numbers).  Similarly, archived press releases or announcements may be paginated.  Handle these by iterating the request pattern or by using a browser automation if needed.  

## 3. Extraction Pipeline  
- **Downloading and checksum:** For each discovered document URL (PDF or HTML page), download the content and compute a **checksum (SHA-256)** to detect duplicates.  Store both raw file and its hash.  This ensures we avoid re-processing identical content (e.g. if same file appears via multiple links).  
- **Text extraction:** Use a robust PDF/text extraction pipeline.  For PDFs: use **Apache Tika** or **pdfminer.six** to extract text.  For scanned PDFs or images (e.g. older archived scans), run an **OCR** (e.g. Tesseract) as fallback.  Nvidia’s evaluation found that a specialized OCR pipeline (NVIDIA NeMo) gave *“more faithful and complete representations”* for retrieval than using a vision LLM.  In practice, use PDFMiner/Tika first (fast, handles embedded text), and if text is missing or gibberish, apply OCR on the PDF pages.  Extract and combine text in reading order.  
- **Metadata normalization:** For each document, extract and normalize metadata into fields: **title**, **publication date**, **author/publisher**, **document type** (e.g. “Annual Report”, “Policy”, “Circular”, “News Release”), **URL**, **language** (likely English for official docs), and **version** (if applicable).  If title/date are not in text, infer from context (e.g. link text).  Ensure dates are parsed as ISO format.  Retain the PDF path/URL for provenance.  For multi-version docs, track versions (see schema below).  

 *Extraction note:* Financial and regulatory reports are often in PDF. As NVIDIA notes, *“extracting useful content from PDFs remains a major challenge”* (tables, charts, formatting complicate parsing) and extraction accuracy *“directly affects retrieval”*, so a robust pipeline (mix of PDF parsers and OCR) is critical.  
 
## 4. Chunking, Embedding, and Vector Storage  
- **Chunking rules:** Break long text into overlapping chunks for embedding.  A common rule is to use **fixed-size chunks** (e.g. 512–1024 tokens) with ~10–20% overlap.  For example, if using 1024-token chunks, overlap 100 tokens (≈10%).  This ensures that a sentence split at a chunk boundary still appears fully in one chunk, preserving context.  The optimal size depends on LLM context window and use case: smaller chunks (~256 tokens) can improve precision for fact-lookup, while larger chunks (~800–1000 tokens) capture more context for summarization.  We recommend starting with ~512 tokens (~3000 characters) chunks and 10–20% overlap, then tuning after testing relevance.  Use a *recursive splitter* (like LangChain’s or custom) to respect sentence boundaries.  
- **Embedding model:** Choose a high-quality sentence embedding model.  Options include OpenAI’s embeddings (e.g. `text-embedding-ada-002` or successor) or open-source models (e.g. *all-MiniLM-L6-v2*, *BGE*, *GTE*, etc.).  As Milvus notes, `text-embedding-ada-002` (1536-d vectors) is a strong default and easy to use, but many modern open-source models (like MiniLM or larger ones) can match its performance on many tasks.  The choice depends on trade-offs: Ada-002’s API is convenient and scales, but has per-call cost and no fine-tuning. Open-source models allow privacy (on-premises) and customization, at the expense of needing GPU resources.  We recommend experimenting with Ada-002 (or its successor) and an open model (e.g. *all-MiniLM-L6-v2*, *BGE-M3*) and choosing based on accuracy vs cost.  
- **Vector Database:** The chunk embeddings are stored in a vector index.  Options:  
  - **pgvector (PostgreSQL extension):** Good if already using PostgreSQL and <100M vectors.  Easy to set up, ACID, but scales less well for huge datasets.  
  - **Pinecone:** Managed service, scales transparently, zero ops (no maintenance). May be costlier.  
  - **ChromaDB:** Open-source, easy Python integration (embeds), good for prototypes, but currently limited to moderate scale.  
  - **Weaviate:** Open-source, supports hybrid search (embeddings + keyword/metadata) and GraphQL API. Scales well with horizontal sharding, but more complex to run.  
  - (Also Milvus or Qdrant as alternatives.)  
  In summary, for a large enterprise pipeline: Pinecone or Milvus/Weaviate are robust; for simpler setups, pgvector or Chroma suffice.  The choice depends on expected document volume and query load.  
- **Pros/Cons (summary from Firecrawl Benchmark):** Pinecone – best for zero-ops at any scale; pgvector – best for PostgreSQL users and <100M docs; Weaviate – excels at hybrid vector+semantic search; Chroma – quick prototyping only.

## 5. Database Schema (Documents, Chunks, Tracking)  
We suggest relational tables for documents and provenance.  Example schema (**column lists**) might be:

| **Table**             | **Columns/Fields**                                                                   | **FK/Notes**                             |
|-----------------------|---------------------------------------------------------------------------------------|------------------------------------------|
| **documents**         | `id (PK)`, `title`, `doc_type` (policy/circular/report/etc.), `publish_date`, `language`, `source_url`, `checksum`, `status` | (No FK)                                  |
| **document_versions** | `version_id (PK)`, `document_id (FK→documents.id)`, `version_label`, `effective_date`, `checksum`, `file_path`         | links to documents                       |
| **document_chunks**   | `chunk_id (PK)`, `version_id (FK→document_versions.version_id)`, `chunk_text`, `chunk_start_pos`, `chunk_end_pos`, `embedding_vector` | links to document_versions               |
| **source_tracking**   | `source_id (PK)`, `source_name`, `source_url`, `last_crawled`                          | tracks each website or feed              |
| **legal_disclaimer**  | `doc_id (FK→documents.id)`, `disclaimer_text` (or `disclaimer_id, doc_id, text`)      | store disclaimers if any per doc         |
| **provenance**        | `prov_id (PK)`, `document_id (FK→documents.id)`, `event_time`, `event_type` (`crawl`, `extract`, etc.), `notes` | logs crawl/extract events                |

For example, **documents** might store one row per unique report/circular title; **document_versions** handles cases with multiple editions; **document_chunks** stores the actual text segments with embeddings; **source_tracking** logs when each official source was last checked.  Columns like `checksum` ensure content integrity, and FKs maintain relationships.  

## 6. Compliance & Privacy Considerations  
- **Copyright/Terms of Use:** Bank of Baroda’s published documents are public, but copyrighted. We will only use them for internal search/indexing (no redistribution). Check the site’s *Terms of Use* and *Disclaimer*.  If any disclaimers appear (e.g. “All content is Bank’s IP”), note them.  We avoid any restriction (e.g. for personal banking FAQs); focus on official reports and circulars.  We will respect `robots.txt` and not bypass any access controls.  (As a legal precedent, courts held that scraping publicly-available site data is likely lawful if not blocked by login.)  
- **PII/Redaction:** The targeted documents (circulars, policy manuals, press releases) typically contain corporate or regulatory info, not individuals’ personal data.  Nonetheless, scan extracted text for any unintended PII (names, account numbers, addresses) and redact it.  Remove phone numbers or personal emails if they appear.  This is unlikely needed for compliance reports, but is a good precaution.  
- **Retention & Auditing:** Do not retain raw documents longer than needed. Establish a **retention policy** (e.g. keep data for “as long as helpful for the RAG index, then purge old versions”). Log all processing steps with audit fields: e.g. in **provenance** we include `event_time` and `event_type`.  Log user-agent and IP of crawler to facilitate any compliance queries. Include logging fields (timestamp, processed_by, process_duration) in pipeline.  
- **Logging fields:** In each table or process log, include fields like `created_at`, `updated_at`, `source_url`, `processing_node` to help trace data lineage. Especially log any data cleaning (redaction of sensitive info).  

## 7. Search Query Strategies  
To find *additional* documents, we recommend targeted Google dorks and site-restricted searches. Examples:  
- **Bank site searches:**  
  - `site:bankofbaroda.bank.in filetype:pdf policy OR guideline OR circular`  
  - `site:bankofbaroda.bank.in "circular" OR "circulars"`  
  - `site:bankofbaroda.bank.in intext:"Download PDF"` (to catch hidden links)  
- **Regulator searches:**  
  - `site:rbi.org.in "Bank of Baroda"` (for RBI orders, circulars, warnings)  
  - `site:sebi.gov.in "Bank of Baroda"` (for enforcement orders, listing info)  
  - `site:iba.org.in "Bank of Baroda"` (IBA announcements involving BoB)  
- **Industry sources:**  
  - Financial news sites (for context, less direct).  
- **Google Advanced:**  
  - Using exact phrases, e.g. `"Department of Financial Services" "Bank of Baroda"` to catch government notices.  
  - SEC filings etc (BoB is not US-listed so skip).  

We will log the specific URLs found.  Priority goes to official domains (*.bankofbaroda.*, *rbi.org.in*, *sebi.gov.in*, *iba.org.in*, *gov.in*).  

## 8. Sample Code (Python pseudocode)  

```python
import requests
from bs4 import BeautifulSoup

session = requests.Session()
session.headers.update({"User-Agent": "MyCrawler/1.0"})

# Example: fetch BoB Policy Documents page
page = session.get("https://bankofbaroda.bank.in/customer-support/policy-documents")
soup = BeautifulSoup(page.text, 'html.parser')

# Find all PDF links on the page
pdf_links = []
for a in soup.find_all('a', href=True):
    href = a['href']
    if href.lower().endswith('.pdf'):
        full_url = href if href.startswith('http') else "https://bankofbaroda.bank.in" + href
        pdf_links.append(full_url)

# Download each PDF
for url in pdf_links:
    resp = session.get(url)
    filename = url.split('/')[-1]
    with open(filename, 'wb') as f:
        f.write(resp.content)
    # Compute checksum, validate, etc.

# --- Extraction & Chunking (pseudocode) ---
from pdfminer.high_level import extract_text
import some_embedding_library as emb

text = extract_text(filename)  # or use OCR if empty
tokens = tokenize(text)        # e.g. split by whitespace
chunks = []
chunk_size = 512
overlap = 50
for i in range(0, len(tokens), chunk_size - overlap):
    chunk = ' '.join(tokens[i : i + chunk_size])
    chunks.append(chunk)

# Generate embeddings for each chunk
embeddings = [ emb.model.encode(chunk) for chunk in chunks ]

# Insert into vector DB
for chunk, vec in zip(chunks, embeddings):
    vector_db.upsert(id=chunk_id, vector=vec, metadata={"text": chunk})
```

This code outlines crawling an HTML page, finding PDF links, downloading them, extracting text (PDFMiner/OCR), chunking (with overlap), and obtaining embeddings.  Real implementation should handle errors, missing data, and dynamic pages (pagination).  

## 9. Timeline & Effort (Mermaid Gantt Chart)  
The following Gantt chart estimates weeks and effort (man-hours) for each phase.  (These are rough estimates and can be adjusted.)  

```mermaid
gantt
    title BoB Documents Extraction Project Timeline
    dateFormat  YYYY-MM-DD
    section Planning & Discovery
    Identify sources and plan   :done, a1, 2026-07-01, 2026-07-07
    Query development (Google dorks) :done, a2, 2026-07-01, 2026-07-03
    section Crawling
    Crawl BoB website (IR & media)  :active, a3, 2026-07-08, 14d
    Crawl RBI/SEBI/IBA sites       :        a4, 2026-07-08, 10d
    Rate-limit & robots.txt checks  :        a5, 2026-07-22, 5d
    section Extraction & Processing
    Download PDFs & compute checksums  :   a6, 2026-07-23, 7d
    Text extraction (pdfminer/Tika)    :   a7, 2026-07-30, 10d
    OCR fallback for scanned docs      :   a8, after a7, 5d
    Metadata normalization             :   a9, after a8, 3d
    section Chunking & Indexing
    Text chunking & embedding generation : a10, 2026-08-10, 7d
    Vector DB setup & indexing            : a11, after a10, 5d
    section Compliance & QA
    PII redaction & legal review     :    a12, after a9, 3d
    Logging/Audit implementation      :    a13, after a12, 2d
    section Total
    Total Project                  :crit, a14, 2026-07-01, 2026-08-25
```

Each task assumes 1–3 people working concurrently.  For example, crawling BoB pages (a3) might take ~40 hours, text extraction (a7) ~60 hours, etc.  Total ~100–150 person-hours.  

## 10. Example Metadata Table & Seed URLs  
An example metadata table (for the **documents** table) might look like:

| doc_id | title                                      | pub_date   | doc_type       | source         | url                                                       |
|--------|--------------------------------------------|------------|----------------|----------------|-----------------------------------------------------------|
| 1      | "Annual Report 2025-26"                    | 2026-05-30 | Annual Report  | BoB IR page    | https://bankofbaroda.bank.in/shareholders-corner/annual-reports |
| 2      | "BoB ESG Policy"                           | 2025-03-22 | Policy Document| BoB Policy page| https://bankofbaroda.bank.in/customer-support/policy-documents  |
| 3      | "Press Release: Q4 FY2025-26 Results"      | 2026-05-05 | Press Release  | BoB Media page | https://bankofbaroda.bank.in/media/press-releases            |
| 4      | "Press Release: RBI imposes penalty on BoB"| 2019-11-20 | Regul. Press Rel.| RBI PR page  | (See RBI site, e.g. Press Rel ID 3126)      |
| 5      | "RBI Amalgamation of Vijaya & Dena with BoB"| 2019-03-30 | Regul. Press Rel.| RBI PR page  | (See RBI site, Press Rel ID 2329)            |
| 6      | "SAT Order: BoB vs SEBI (Jaltarang Motels)"| 2000-08-?? | SEBI Order     | SEBI site      | https://www.sebi.gov.in/satorders/BoB.html                 |

*Sample rows:* For each document, we record title, publication date, type, and source URL.  Note that URLs from regulator sites (RBI, SEBI) are cited by their ID or path (above we give Wikipedia/SEBI references).  

**Priority seed URLs to start crawling:**  
- BoB IR/policies: `https://bankofbaroda.bank.in/customer-support/policy-documents`  
- BoB press releases: `https://bankofbaroda.bank.in/media/press-releases`  
- BoB announcements archive: `https://bankofbaroda.bank.in/media/press-releases/archives`  
- BoB annual reports: `https://bankofbaroda.bank.in/shareholders-corner/annual-reports`  
- BoB LODR disclosures: `https://bankofbaroda.bank.in/shareholders-corner/disclosures-under-sebi-listing-regulations`  
- RBI press releases (e.g. IDs 2329 and 3126): *Press Release archive on RBI site* (March 2019 and Nov 2019).  
- SEBI SAT orders: `https://www.sebi.gov.in/satorders/BoB.html`.  

Collectively, this strategy covers primary sources of BoB-related documents. We will iterate discovery (Section 7 queries) and crawling until no new links appear.  

**Sources:** We used Bank of Baroda’s official site for source pages, RBI press releases, SEBI orders, and technical references on PDF extraction, chunking, embeddings, and vector DBs to inform this plan. The RAG pipeline diagram (Figure 1) is adapted from NVIDIA’s RAG 101 guide.