import os
import re
import csv
import time
import hashlib
import urllib3
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
from datetime import datetime

# Suppress SSL certificate verification warnings if needed
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class BoBDownloader:
    def __init__(self, markdown_path='deep-research-report.md', output_dir='recent_bob_documents'):
        self.markdown_path = markdown_path
        self.output_dir = output_dir
        self.metadata_file = os.path.join(output_dir, 'metadata.csv')
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Connection': 'keep-alive'
        })
        self.delay = 1.5  # Seconds between requests
        
        # Track downloaded file checksums to prevent duplicates
        self.checksums = set()
        self.metadata_records = []
        
        # Create output directory
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Load existing metadata if any
        self._load_existing_metadata()

    def _load_existing_metadata(self):
        """Loads already downloaded files and checksums to avoid duplicates."""
        if os.path.exists(self.metadata_file):
            try:
                with open(self.metadata_file, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        if row.get('checksum'):
                            self.checksums.add(row.get('checksum'))
                        self.metadata_records.append(row)
                print(f"Loaded {len(self.checksums)} existing records from metadata.csv.")
            except Exception as e:
                print(f"Error loading existing metadata: {e}")

    def sanitize_filename(self, name):
        """Sanitizes filename for safe usage on Windows filesystem."""
        # Replace characters that are invalid in Windows filenames
        for char in r'<>:"/\|?*':
            name = name.replace(char, '_')
        # Limit length to avoid path length issues
        return name[:150]

    def get_sha256(self, content):
        """Calculates SHA-256 hash of binary content."""
        return hashlib.sha256(content).hexdigest()

    def extract_urls_from_markdown(self):
        """Parses the markdown file and extracts seed URLs for crawling."""
        if not os.path.exists(self.markdown_path):
            print(f"Error: Markdown file {self.markdown_path} not found.")
            return []

        print(f"Parsing URLs from {self.markdown_path}...")
        urls = []
        # Regex to find links
        url_regex = re.compile(r'https?://[a-zA-Z0-9.\-_/=?&%#+~]+')
        
        with open(self.markdown_path, 'r', encoding='utf-8') as f:
            for line in f:
                # Find all URLs in the line
                found = url_regex.findall(line)
                for url in found:
                    # Clean trailing parentheses/brackets/markdown link syntax
                    url = url.rstrip(')., ]')
                    parsed = urlparse(url)
                    # Filter for target domains mentioned in the report
                    if any(domain in parsed.netloc for domain in ['bankofbaroda.bank.in', 'bankofbaroda.in', 'sebi.gov.in', 'rbi.org.in']):
                        if url not in urls:
                            urls.append(url)
                            
        print(f"Extracted {len(urls)} target seed URLs from markdown:")
        for u in urls:
            print(f"  - {u}")
        return urls

    def get_document_type(self, url, anchor_text=""):
        """Infers the document type based on URL pattern and anchor text."""
        combined = (url.lower() + " " + anchor_text.lower()).strip()
        if 'policy' in combined:
            return 'Policy Document'
        elif 'annual-report' in combined or 'annual report' in combined:
            return 'Annual Report'
        elif 'press-release' in combined or 'press release' in combined:
            return 'Press Release'
        elif 'satorders' in combined or 'sebi.gov.in/satorders' in combined:
            return 'SEBI SAT Order'
        elif 'rbi.org.in' in combined:
            return 'RBI Press Release/Circular'
        elif 'disclosure' in combined:
            return 'Regulatory Disclosure'
        else:
            return 'Document'

    def is_magazine(self, url, anchor_text=""):
        """Checks if a document is a magazine, newsletter, or journal to ignore it."""
        combined = (url.lower() + " " + anchor_text.lower()).strip()
        magazine_keywords = ['magazine', 'newsletter', 'journal', 'bulletin', 'bobmaitri', 'maitri', 'bob-maitri']
        return any(keyword in combined for keyword in magazine_keywords)

    def download_file(self, url, doc_type, title, source_url):
        """Downloads a single document and updates metadata."""
        time.sleep(self.delay)
        print(f"Downloading: {url} ...")
        try:
            resp = self.session.get(url, timeout=30, verify=False)
            if resp.status_code != 200:
                print(f"  Failed to download. HTTP Status: {resp.status_code}")
                return False
            
            content = resp.content
            checksum = self.get_sha256(content)
            
            if checksum in self.checksums:
                print("  Skipping. File already downloaded (duplicate checksum).")
                return True

            # Determine filename
            parsed_url = urlparse(url)
            filename = os.path.basename(parsed_url.path)
            
            # If filename does not contain document extension, check headers or use sanitized title
            if not any(filename.lower().endswith(ext) for ext in ['.pdf', '.docx', '.xlsx', '.xls', '.doc']):
                content_disposition = resp.headers.get('Content-Disposition')
                if content_disposition and 'filename=' in content_disposition:
                    # Extract filename from header
                    fname_match = re.findall(r'filename="?([^";]+)"?', content_disposition)
                    if fname_match:
                        filename = fname_match[0]
                
                # If still generic, create from title
                if not any(filename.lower().endswith(ext) for ext in ['.pdf', '.docx', '.xlsx', '.xls', '.doc']):
                    ext = '.pdf' # Default to pdf
                    if 'application/vnd.openxmlformats-officedocument' in resp.headers.get('Content-Type', ''):
                        ext = '.docx'
                    filename = self.sanitize_filename(title) + ext

            filename = self.sanitize_filename(filename)
            local_path = os.path.join(self.output_dir, filename)
            
            # Save file
            with open(local_path, 'wb') as f:
                f.write(content)
            
            self.checksums.add(checksum)
            
            # Record metadata
            record = {
                'id': len(self.metadata_records) + 1,
                'title': title,
                'doc_type': doc_type,
                'publish_date': datetime.now().strftime('%Y-%m-%d'),
                'language': 'English',
                'source_url': source_url,
                'download_url': url,
                'local_path': os.path.relpath(local_path, start=os.path.dirname(self.metadata_file)),
                'checksum': checksum,
                'status': 'Downloaded',
                'timestamp': datetime.now().isoformat()
            }
            self.metadata_records.append(record)
            self.save_metadata()
            print(f"  Saved to {local_path} successfully.")
            return True
            
        except Exception as e:
            print(f"  Error downloading {url}: {e}")
            return False

    def save_metadata(self):
        """Saves metadata list to CSV file."""
        if not self.metadata_records:
            return
            
        keys = self.metadata_records[0].keys()
        with open(self.metadata_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=keys)
            writer.writeheader()
            writer.writerows(self.metadata_records)

    def crawl_page(self, url):
        """Scrapes the page at `url` and discovers PDF/document download links."""
        time.sleep(self.delay)
        print(f"\nCrawling page: {url}")
        try:
            resp = self.session.get(url, timeout=30, verify=False)
            if resp.status_code != 200:
                print(f"Failed to crawl {url}. Status code: {resp.status_code}")
                return
                
            soup = BeautifulSoup(resp.text, 'html.parser')
            links_found = 0
            
            # Find all anchor tags
            for a in soup.find_all('a', href=True):
                href = a['href']
                anchor_text = a.get_text(strip=True) or a.get('title', '').strip() or "Untitled Document"
                
                # Exclude internal page anchors and javascript voids
                if href.startswith('#') or href.startswith('javascript:'):
                    continue
                    
                full_url = urljoin(url, href)
                
                # Check if the link points to a document
                parsed_full = urlparse(full_url)
                if any(parsed_full.path.lower().endswith(ext) for ext in ['.pdf', '.docx', '.xlsx', '.xls', '.doc']):
                    if self.is_magazine(full_url, anchor_text):
                        print(f"  Skipping magazine/newsletter/journal: {full_url} ({anchor_text})")
                        continue
                    doc_type = self.get_document_type(full_url, anchor_text)
                    self.download_file(full_url, doc_type, anchor_text, url)
                    links_found += 1
            
            print(f"Page crawl complete. Discovered and processed {links_found} document links.")
            
        except Exception as e:
            print(f"Error crawling {url}: {e}")

    def run(self):
        """Main orchestrator function."""
        # 1. Extract URLs from markdown
        seed_urls = self.extract_urls_from_markdown()
        if not seed_urls:
            print("No seed URLs found to crawl. Exiting.")
            return
            
        print("\nStarting crawl & download process...")
        for url in seed_urls:
            # If the seed URL itself directly points to a PDF/document, download it
            parsed = urlparse(url)
            if any(parsed.path.lower().endswith(ext) for ext in ['.pdf', '.docx', '.xlsx', '.xls', '.doc']):
                if self.is_magazine(url, "Seed Direct Document"):
                    print(f"Skipping magazine/newsletter/journal seed: {url}")
                    continue
                doc_type = self.get_document_type(url)
                self.download_file(url, doc_type, "Seed Direct Document", url)
            else:
                # Crawl the page to find document links
                self.crawl_page(url)
                
        print("\nProcess finished.")
        print(f"Total downloaded/registered files: {len(self.metadata_records)}")
        print(f"Metadata file updated: {self.metadata_file}")

if __name__ == '__main__':
    downloader = BoBDownloader()
    downloader.run()
