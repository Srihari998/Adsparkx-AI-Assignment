import os
import re
import hashlib
import numpy as np
from typing import List, Tuple, Dict, Any
from langchain_core.embeddings import Embeddings
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document

from src.config import Config, VECTOR_STORE_DIR

class LocalHashingEmbeddings(Embeddings):
    def __init__(self, dim: int = 384):
        self.dim = dim
        
    def _embed(self, s: str) -> List[float]:
        w = re.findall(r'\w+', s.lower())
        if not w:
            return [0.0] * self.dim
            
        v = np.zeros(self.dim)
        for x in w:
            h = int(hashlib.md5(x.encode('utf-8')).hexdigest(), 16)
            idx = h % self.dim
            sign = 1 if ((h >> 8) & 1) else -1
            v[idx] += sign
            
        norm = np.linalg.norm(v)
        if norm > 0:
            v = v / norm
            
        return v.tolist()

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._embed(text)


def get_embedding_model(prov: str, key: str = None) -> Embeddings:
    key = key or Config.get_api_key(prov)
    
    if prov.lower() == "gemini" and key:
        try:
            from langchain_google_genai import GoogleGenerativeAIEmbeddings
            return GoogleGenerativeAIEmbeddings(
                model="models/text-embedding-004",
                google_api_key=key
            )
        except Exception:
            pass
            
    elif prov.lower() == "openai" and key:
        try:
            from langchain_openai import OpenAIEmbeddings
            return OpenAIEmbeddings(
                model="text-embedding-3-small",
                openai_api_key=key
            )
        except Exception:
            pass

    try:
        from langchain_community.embeddings import HuggingFaceEmbeddings
        return HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            encode_kwargs={'normalize_embeddings': True}
        )
    except Exception:
        pass
        
    return LocalHashingEmbeddings(dim=384)


def retrieve_context(q: str, provider: str = None, api_key: str = None, 
                     k: int = None, th: float = None) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], float]:
    prov = provider or Config.DEFAULT_PROVIDER
    key = api_key or Config.get_api_key(prov)
    k = k or Config.RETRIEVAL_TOP_K
    th = th or Config.RETRIEVAL_CONFIDENCE_THRESHOLD
    
    if not os.path.exists(VECTOR_STORE_DIR) or not os.listdir(VECTOR_STORE_DIR):
        return [], [], 0.0
        
    raw = None
    try:
        emb = get_embedding_model(prov, key)
        db = FAISS.load_local(str(VECTOR_STORE_DIR), emb, allow_dangerous_deserialization=True)
        if db.index.d == 384 and type(emb).__name__ not in ("HuggingFaceEmbeddings", "LocalHashingEmbeddings"):
            try:
                from langchain_community.embeddings import HuggingFaceEmbeddings
                emb = HuggingFaceEmbeddings(
                    model_name="sentence-transformers/all-MiniLM-L6-v2",
                    encode_kwargs={'normalize_embeddings': True}
                )
                db = FAISS.load_local(str(VECTOR_STORE_DIR), emb, allow_dangerous_deserialization=True)
            except Exception:
                emb = LocalHashingEmbeddings(dim=384)
                db = FAISS.load_local(str(VECTOR_STORE_DIR), emb, allow_dangerous_deserialization=True)
        raw = db.similarity_search_with_score(q, k=k)
    except Exception as e:
        print(f"Primary retrieval failed: {e}. Trying fallbacks...")
        try:
            from langchain_community.embeddings import HuggingFaceEmbeddings
            emb = HuggingFaceEmbeddings(
                model_name="sentence-transformers/all-MiniLM-L6-v2",
                encode_kwargs={'normalize_embeddings': True}
            )
            db = FAISS.load_local(str(VECTOR_STORE_DIR), emb, allow_dangerous_deserialization=True)
            raw = db.similarity_search_with_score(q, k=k)
        except Exception as e2:
            try:
                emb = LocalHashingEmbeddings(dim=384)
                db = FAISS.load_local(str(VECTOR_STORE_DIR), emb, allow_dangerous_deserialization=True)
                raw = db.similarity_search_with_score(q, k=k)
            except Exception as e3:
                import traceback
                with open("retrieval_error.log", "w") as f:
                    traceback.print_exc(file=f)
                return [], [], 0.0

    res = []
    mc = 0.0
    
    for doc, dist in raw:
        conf = float(1.0 / (1.0 + dist))
        if conf > mc:
            mc = conf
            
        res.append({
            "content": doc.page_content,
            "source": doc.metadata.get("source", "unknown"),
            "type": doc.metadata.get("type", "unknown"),
            "page": doc.metadata.get("page"),
            "section": doc.metadata.get("section"),
            "confidence": round(conf, 3)
        })
        
    hi = [x for x in res if x["confidence"] >= th]
    lo = [x for x in res if x["confidence"] < th]
    
    return hi, lo, mc
