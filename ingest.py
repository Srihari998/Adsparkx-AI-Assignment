import os
import re
import glob
from pathlib import Path
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document

from src.config import Config, DATA_DIR, VECTOR_STORE_DIR
from src.rag_pipeline import get_embedding_model

def parse_markdown_sections(p: Path) -> list[Document]:
    fn = p.name
    with open(p, "r", encoding="utf-8") as f:
        txt = f.read()
    
    sec = re.split(r'(?=\n#+\s+)', "\n" + txt)
    docs = []
    cur = "Introduction"
    
    spl = RecursiveCharacterTextSplitter(
        chunk_size=Config.CHUNK_SIZE,
        chunk_overlap=Config.CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""]
    )
    
    for s in sec:
        if not s.strip():
            continue
        
        m = re.match(r'\n#+\s+(.*)', s)
        if m:
            cur = m.group(1).strip()
            
        chk = spl.split_text(s)
        for c in chk:
            if c.strip():
                meta = {
                    "source": fn,
                    "section": cur,
                    "type": "markdown"
                }
                docs.append(Document(page_content=c.strip(), metadata=meta))
                
    return docs

def parse_pdf(p: Path) -> list[Document]:
    fn = p.name
    docs = []
    
    try:
        r = PdfReader(p)
        spl = RecursiveCharacterTextSplitter(
            chunk_size=Config.CHUNK_SIZE,
            chunk_overlap=Config.CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        
        for n, pg in enumerate(r.pages, 1):
            txt = pg.extract_text()
            if not txt.strip():
                continue
                
            chk = spl.split_text(txt)
            for c in chk:
                if c.strip():
                    meta = {
                        "source": fn,
                        "page": n,
                        "type": "pdf"
                    }
                    docs.append(Document(page_content=c.strip(), metadata=meta))
    except Exception as e:
        print(f"Error reading PDF {fn}: {e}")
        
    return docs

def run_ingestion(prov: str = None, key: str = None):
    print("Starting knowledge base ingestion...")
    
    if not DATA_DIR.exists():
        print(f"Data directory {DATA_DIR} does not exist. Creating and generating sample files...")
        os.makedirs(DATA_DIR, exist_ok=True)
        from utils.generate_kb_docs import generate_kb
        generate_kb()
        
    pdf = DATA_DIR / "cloudflow_billing_policy.pdf"
    if not pdf.exists():
        print("Generating billing policy PDF...")
        from utils.create_sample_pdf import create_billing_policy_pdf
        create_billing_policy_pdf(str(pdf))
        
    docs = []
    
    mds = glob.glob(str(DATA_DIR / "*.md"))
    for p in mds:
        print(f"Processing Markdown: {os.path.basename(p)}")
        docs.extend(parse_markdown_sections(Path(p)))
        
    pdfs = glob.glob(str(DATA_DIR / "*.pdf"))
    for p in pdfs:
        print(f"Processing PDF: {os.path.basename(p)}")
        docs.extend(parse_pdf(Path(p)))
        
    if not docs:
        print("No documents found to index.")
        return
        
    print(f"Total document chunks created: {len(docs)}")
    
    prov = prov or Config.DEFAULT_PROVIDER
    key = key or Config.get_api_key(prov)
    
    emb = get_embedding_model(prov, key)
    
    print(f"Generating embeddings using {emb.__class__.__name__}...")
    db = FAISS.from_documents(docs, emb)
    
    os.makedirs(VECTOR_STORE_DIR, exist_ok=True)
    db.save_local(str(VECTOR_STORE_DIR))
    print(f"Successfully saved FAISS index to {VECTOR_STORE_DIR}")

if __name__ == "__main__":
    run_ingestion()

