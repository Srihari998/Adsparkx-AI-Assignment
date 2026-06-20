import os
import json
import re
from typing import Dict, Any, List
from pydantic import BaseModel, Field

from src.config import Config

class PersonaDetectionResult(BaseModel):
    persona: str
    sentiment: str
    sentiment_score: float = 0.5
    emotions: List[str] = Field(default_factory=list)
    confidence: float
    reasoning: str

def rule_based_fallback_detect(msg: str) -> Dict[str, Any]:
    s = msg.lower()
    
    t_kw = [
        "api", "log", "logs", "error", "exception", "config", "token", "header", "ssl", "dns", 
        "endpoint", "curl", "json", "request", "port", "ip", "db", "query", "route", "trace", 
        "auth", "failover", "replica", "vpu", "ram", "ssd", "docker", "node", "python", "php", 
        "server", "client", "sdk", "payload", "bad request", "401", "404", "500"
    ]
    
    f_kw = [
        "frustrated", "annoyed", "angry", "terrible", "worst", "useless", "waste", "ridiculous", 
        "nothing works", "broken", "sucks", "hate", "urgently", "fix this", "emergency", "fail", 
        "horrible", "awful", "crap", "unacceptable", "nonsense", "stop", "cancel", "disaster", 
        "garbage", "poor", "slow", "down", "disappointed", "waiting", "waiting forever", "stuck"
    ]
    
    e_kw = [
        "impact", "operation", "cost", "sla", "credit", "business", "pricing", "billing", 
        "revenue", "loss", "uptime", "customer", "timeline", "delay", "quarter", "report", 
        "operations", "financial", "roi", "executive", "company", "organization", "plan", 
        "refund", "dispute", "invoice", "product", "order", "delivery", "item", "package", 
        "received", "got", "shipment", "shipped", "buy", "purchase", "charge", "contract"
    ]
    
    pos = ["good", "great", "excellent", "thanks", "thank you", "perfect", "resolved", "solved", "happy", "fine", "ok"]
    neg = ["bad", "wrong", "fail", "broken", "error", "worst", "terrible", "slow", "angry", "frustrated", "issue", "problem", "cannot"]

    tc = sum(1 for w in t_kw if w in s)
    fc = sum(1 for w in f_kw if w in s)
    exc = len(re.findall(r'!+', msg))
    fc += exc
    if msg.isupper() and len(msg) > 5:
        fc += 2
        
    ec = sum(1 for w in e_kw if w in s)
    
    pc = sum(1 for w in pos if w in s)
    nc = sum(1 for w in neg if w in s)
    
    score = 0.5
    if pc > 0 or nc > 0:
        tot = pc + nc
        score = pc / tot
        if nc > pc and exc > 0:
            score = max(0.0, score - 0.1)
    elif fc > 0:
        score = 0.25
        
    if fc > 0 and fc >= tc and fc >= ec:
        p = "Frustrated User"
        c = min(0.5 + (fc * 0.1), 0.9)
    elif tc > ec and tc >= fc:
        p = "Technical Expert"
        c = min(0.5 + (tc * 0.1), 0.9)
    elif ec > tc and ec >= fc:
        p = "Business Executive"
        c = min(0.5 + (ec * 0.1), 0.9)
    else:
        if any(w in s for w in ["product", "order", "received", "got", "billing", "invoice"]):
            if fc > 0 or score < 0.4:
                p = "Frustrated User"
            else:
                p = "Business Executive"
        else:
            p = "Technical Expert"
        c = 0.5
        
    if score < 0.4:
        sent = "Negative"
    elif score > 0.6:
        sent = "Positive"
    else:
        sent = "Neutral"
        
    emots = []
    if fc > 0 or sent == "Negative":
        if "angry" in s or "unacceptable" in s or exc > 1:
            emots.append("Angry")
        if "disappointed" in s or "worst" in s:
            emots.append("Disappointed")
        if not emots:
            emots.append("Frustrated")
    elif sent == "Positive":
        emots.append("Satisfied")
    else:
        emots.append("Calm")
        
    reason = (
        f"Rule-based classification. Match: Tech={tc}, Frust={fc}, Exec={ec}. "
        f"Keywords: " + ", ".join([w for w in (t_kw + f_kw + e_kw) if w in s][:4])
    )
    
    return {
        "persona": p,
        "sentiment": sent,
        "sentiment_score": round(score, 2),
        "emotions": emots,
        "confidence": round(c, 2),
        "reasoning": reason
    }


class PersonaDetector:
    def __init__(self, provider: str = None, api_key: str = None):
        self.prov = provider or Config.DEFAULT_PROVIDER
        self.key = api_key or Config.get_api_key(self.prov)
        
    def detect(self, msg: str, context_string: str = "") -> PersonaDetectionResult:
        if not msg.strip():
            return PersonaDetectionResult(
                persona="Technical Expert",
                sentiment="Neutral",
                sentiment_score=0.5,
                emotions=["Calm"],
                confidence=1.0,
                reasoning="Empty message."
            )
            
        if not self.key:
            res = rule_based_fallback_detect(msg)
            return PersonaDetectionResult(**res)
            
        sys_p = (
            "You are an expert customer service triager. Your task is to analyze the incoming message "
            "from a customer and classify it into one of three distinct personas:\n\n"
            "1. Technical Expert:\n"
            "   - Uses technical terms (APIs, tokens, SSL, database configurations, ports, DNS records, logs).\n"
            "   - Wants root cause analysis, error codes, and step-by-step logs.\n"
            "2. Frustrated User:\n"
            "   - Expresses negative emotions (anger, disappointment, annoyance, irritation).\n"
            "   - Complains about things not working, requests refunds, uses CAPITAL letters, exclamation marks, or words like 'worst', 'useless', 'waste'.\n"
            "3. Business Executive:\n"
            "   - Focused on business outcomes, operations, and cost/impact.\n"
            "   - Asks about timelines, SLA commitments, billing structures, or operational impact.\n"
            "   - Includes product purchase, delivery, or general customer support issues (e.g. 'i got wrong product' or billing updates) without deep tech details.\n\n"
            "Also analyze:\n"
            "  - Sentiment (Positive, Neutral, Negative)\n"
            "  - Sentiment score: float from 0.0 (highly negative) to 1.0 (highly positive)\n"
            "  - Emotion labels list (e.g. ['Frustrated', 'Disappointed', 'Angry', 'Satisfied', 'Calm'])\n"
            "  - Classification confidence (0.0 to 1.0)\n\n"
            "Return your analysis strictly as a raw JSON object with the following schema, and do not include any markdown fences or explanations:\n"
            "{\n"
            '  "persona": "Technical Expert" | "Frustrated User" | "Business Executive",\n'
            '  "sentiment": "Positive" | "Neutral" | "Negative",\n'
            '  "sentiment_score": 0.25,\n'
            '  "emotions": ["Frustrated", "Disappointed"],\n'
            '  "confidence": 0.85,\n'
            '  "reasoning": "Detailed reason for persona classification. Reference specific keywords that triggered this, e.g. User mentioned order/product terms."\n'
            "}"
        )
        
        u_content = f"User message to analyze:\n\"{msg}\""
        if context_string:
            u_content = f"Conversation History:\n{context_string}\n\nLatest user message to analyze:\n\"{msg}\""
            
        try:
            if self.prov.lower() == "gemini":
                from langchain_google_genai import ChatGoogleGenerativeAI
                llm = ChatGoogleGenerativeAI(
                    model=Config.DEFAULT_GEMINI_MODEL,
                    google_api_key=self.key,
                    temperature=0.0
                )
            elif self.prov.lower() == "openai":
                from langchain_openai import ChatOpenAI
                llm = ChatOpenAI(
                    model=Config.DEFAULT_OPENAI_MODEL,
                    openai_api_key=self.key,
                    temperature=0.0
                )
            else:
                raise ValueError(f"Unknown LLM provider: {self.prov}")
                
            response = llm.invoke([
                ("system", sys_p),
                ("user", u_content)
            ])
            
            content = response.content.strip()
            content = re.sub(r'^```json\s*|\s*```$', '', content, flags=re.MULTILINE)
            
            data = json.loads(content)
            
            p = data.get("persona")
            if p not in ["Technical Expert", "Frustrated User", "Business Executive"]:
                if "tech" in str(p).lower():
                    p = "Technical Expert"
                elif "frust" in str(p).lower() or "angr" in str(p).lower():
                    p = "Frustrated User"
                else:
                    p = "Business Executive"
                    
            sent = data.get("sentiment", "Neutral")
            if sent not in ["Positive", "Neutral", "Negative"]:
                sent = "Neutral"
                
            score = float(data.get("sentiment_score", 0.5))
            emots = data.get("emotions", ["Neutral"])
            if not isinstance(emots, list):
                emots = [emots]
                
            c = float(data.get("confidence", 0.7))
            reason = data.get("reasoning", "LLM Analysis")
            
            return PersonaDetectionResult(
                persona=p,
                sentiment=sent,
                sentiment_score=score,
                emotions=emots,
                confidence=c,
                reasoning=reason
            )
            
        except Exception as e:
            print(f"LLM Persona Detection failed: {e}. Falling back to rule-based.")
            res = rule_based_fallback_detect(msg)
            return PersonaDetectionResult(**res)
