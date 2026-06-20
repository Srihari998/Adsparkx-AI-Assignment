import os
import json
import re
from datetime import datetime
from typing import List, Dict, Any, Tuple
from src.config import Config

class EscalationManager:
    def __init__(self, provider: str = None, api_key: str = None):
        self.prov = provider or Config.DEFAULT_PROVIDER
        self.key = api_key or Config.get_api_key(self.prov)

    def calculate_frustration_score(self, msg: str, sent: str) -> float:
        kw = [
            "frustrated", "annoyed", "angry", "terrible", "worst", "useless", "waste", 
            "ridiculous", "crap", "sucks", "nonsense", "garbage", "horrible", "broken", 
            "unacceptable", "disappointed", "slow", "down", "fail", "broken", "immediate",
            "wrong", "mistake", "error", "useless", "rubbish"
        ]
        
        score = 0.0
        s = msg.lower()
        
        for w in kw:
            if w in s:
                score += 0.15
                
        exc = s.count("!")
        score += min(exc * 0.1, 0.3)
        
        words = [w for w in msg.split() if w.isalpha()]
        if len(words) >= 3:
            up = [w for w in words if w.isupper()]
            if len(up) / len(words) > 0.5:
                score += 0.3
                
        if sent == "Negative":
            score += 0.25
        elif sent == "Positive":
            score -= 0.20
            
        return float(max(0.0, min(score, 1.0)))

    def check_escalation(self, user_message: str, history: List[Dict[str, Any]], 
                         max_confidence: float, retrieved_chunks: List[Dict[str, Any]],
                         current_sentiment: str) -> Tuple[bool, str]:
        msg, hist, mc, chunks, sent = user_message, history, max_confidence, retrieved_chunks, current_sentiment
        s = msg.lower()
        for kw in Config.SENSITIVE_KEYWORDS:
            if re_search_word(kw, s):
                return True, f"Sensitive query keyword detected: '{kw}'"
                
        if not chunks:
            return True, "No relevant documents found in knowledge base"
        if mc < Config.RETRIEVAL_CONFIDENCE_THRESHOLD:
            return True, f"Retrieval confidence ({mc:.2f}) is below threshold ({Config.RETRIEVAL_CONFIDENCE_THRESHOLD:.2f})"
            
        frust = self.calculate_frustration_score(msg, sent)
        if frust >= Config.FRUSTRATION_THRESHOLD:
            return True, f"User frustration score ({frust:.2f}) exceeded threshold ({Config.FRUSTRATION_THRESHOLD:.2f})"
            
        nt = 0
        if sent == "Negative":
            nt += 1
            
        for x in reversed(hist):
            is_user = x["role"] == "user" if "role" in x else True
            if is_user:
                meta = x.get("metadata", {})
                val = meta.get("sentiment", "Neutral")
                if val == "Negative":
                    nt += 1
                else:
                    break
                    
            if nt >= Config.CONSECUTIVE_NEGATIVE_TURNS_THRESHOLD:
                return True, f"Customer sentiment has been negative for {Config.CONSECUTIVE_NEGATIVE_TURNS_THRESHOLD} consecutive turns"
                
        h_kw = ["human", "agent", "support representative", "talk to someone", "person", "representative", "real person", "operator", "supervisor"]
        if any(w in s for w in h_kw):
            return True, "Customer explicitly requested a human representative"

        return False, ""

    def generate_handoff_summary(self, session_id: str, last_message: str, 
                                 persona: str, confidence: float, history: List[Dict[str, Any]], 
                                 high_conf_docs: List[Dict[str, Any]], 
                                 low_conf_docs: List[Dict[str, Any]], 
                                 escalation_reason: str) -> Dict[str, Any]:
        sid, msg, pers, conf, hist, hi, lo, reason = session_id, last_message, persona, confidence, history, high_conf_docs, low_conf_docs, escalation_reason
        t = datetime.now().isoformat()
        
        tx = []
        idx = 1
        for x in hist:
            if "role" in x:
                tx.append({
                    "turn": idx,
                    "user": x["content"] if x["role"] == "user" else None,
                    "assistant": x["content"] if x["role"] == "assistant" else None
                })
                if x["role"] == "assistant":
                    idx += 1
            else:
                tx.append({
                    "turn": idx,
                    "user": x.get("user"),
                    "assistant": x.get("assistant")
                })
                idx += 1
                
        last_is_ast = True
        if hist:
            if "role" in hist[-1]:
                last_is_ast = (hist[-1]["role"] == "assistant")
        if last_is_ast:
            tx.append({
                "turn": idx,
                "user": msg,
                "assistant": "[No Response - Escalated]"
            })
            
        docs = []
        for x in hi:
            docs.append({
                "source": x["source"],
                "chunk": f"{'Page ' + str(x['page']) if x.get('page') else 'Section ' + str(x.get('section'))} - {x['content'][:60]}...",
                "confidence": x.get("confidence", 0.0)
            })
        for x in lo:
            docs.append({
                "source": x["source"],
                "chunk": f"[Low Confidence] {'Page ' + str(x['page']) if x.get('page') else 'Section ' + str(x.get('section'))} - {x['content'][:60]}...",
                "confidence": x.get("confidence", 0.0)
            })

        if self.key:
            sys_p = (
                "You are a customer service system manager. A customer support conversation has just "
                "been escalated to a human agent. Your task is to generate a structured handoff summary "
                "in JSON format. Analyze the conversation history, the escalation reason, and documents. "
                "Return a raw JSON object matching the following schema without any markdown blocks:\n\n"
                "{\n"
                '  "timestamp": "ISO-8601 timestamp string",\n'
                '  "persona": "Technical Expert" | "Frustrated User" | "Business Executive",\n'
                '  "confidence": 0.85,\n'
                '  "issue_summary": "Synthesized 1-sentence explanation of what the user is experiencing",\n'
                '  "conversation_history": [\n'
                '    {"turn": 1, "user": "...", "assistant": "..."}\n'
                '  ],\n'
                '  "documents_used": [\n'
                '    {"source": "doc1.md", "chunk": "Snippet description", "confidence": 0.85}\n'
                '  ],\n'
                '  "attempted_steps": [\n'
                '    "1. Searched database for X (Y results, max confidence Z)",\n'
                '    "2. Classified customer state..."\n'
                '  ],\n'
                '  "recommended_next_steps": [\n'
                '    "1. Actionable step 1",\n'
                '    "2. Actionable step 2"\n'
                '  ],\n'
                '  "escalation_reason": "Specific reason why the ticket was escalated"\n'
                "}"
            )
            
            u_content = (
                f"Escalation Reason: {reason}\n"
                f"Customer Persona: {pers} (Confidence: {conf})\n"
                f"Retrieved Documents: {json.dumps(docs)}\n"
                f"Conversation History: {json.dumps(tx)}\n\n"
                f"Generate JSON summary:"
            )
            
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
                    raise ValueError("Unknown provider")
                    
                response = llm.invoke([
                    ("system", sys_p),
                    ("user", u_content)
                ])
                
                content = response.content.strip()
                content = re.sub(r'^```json\s*|\s*```$', '', content, flags=re.MULTILINE)
                
                data = json.loads(content)
                req = ["timestamp", "persona", "confidence", "issue_summary", "conversation_history", "documents_used", "attempted_steps", "recommended_next_steps", "escalation_reason"]
                if all(k in data for k in req):
                    return data
            except Exception as e:
                print(f"Failed to generate LLM handoff summary: {e}. Falling back to rule-based.")

        user_msgs = []
        for x in hist:
            if "role" in x:
                if x["role"] == "user":
                    user_msgs.append(x["content"])
            else:
                if x.get("user"):
                    user_msgs.append(x["user"])
        raw_text = msg + " " + " ".join(user_msgs)
        raw_lower = raw_text.lower()
        
        issue = f"Customer reported issues relating to '{msg[:50]}...'"
        steps = []
        rec = []
        
        max_s = 0.0
        if docs:
            max_s = max(x["confidence"] for x in docs)
            
        steps.append(f"Searched knowledge base for: '{msg[:40]}' ({len(docs)} total matches, max confidence {max_s:.2f})")
        
        if any(w in raw_lower for w in ["product", "order", "delivery", "item", "package", "wrong product", "wrong item"]):
            issue = "Product fulfillment mismatch: Customer received the wrong item/product."
            steps.append("Identified order/product keywords. Query flagged as business operations transaction.")
            rec = [
                "1. Look up user session/email in the admin dashboard to retrieve Order ID.",
                "2. Verify the SKU of the shipped product against the ordered item SKU in inventory database.",
                "3. Check shipping/warehouse barcode scanning logs for order fulfillment errors.",
                "4. Process a complimentary priority replacement or refund if requested, adhering to the 7-day SaaS trial rule.",
                "5. Offer a 10% CloudFlow service credit for the delivery inconvenience."
            ]
        elif any(w in raw_lower for w in ["billing", "refund", "invoice", "charge", "dispute"]):
            issue = "Billing inquiry: Refund request or invoice charge dispute."
            steps.append("Scanned billing-related terms. Consulted refund_policy.md and cloudflow_billing_policy.pdf.")
            rec = [
                "1. Open billing logs in Stripe/payment console for recent invoice transaction IDs.",
                "2. Check if the refund request falls within the active 7-day subscription trial cutoff.",
                "3. If annual account, check if request is within 30 days of renewal for a prorated refund (minus 10% fee).",
                "4. Update invoice state or decline request politely if the 60-day billing dispute window has expired."
            ]
        elif any(w in raw_lower for w in ["api", "token", "header", "unauthorized", "401"]):
            issue = "Technical Integration: API authentication failure (401 error)."
            steps.append("Scanned API logs. Consulted api_authentication.md.")
            rec = [
                "1. Check backend API logs for the client's request payload and source IP.",
                "2. Verify if the client is prefixing the header value correctly with 'Bearer ' in the request.",
                "3. Ensure the API key has not expired or been rotated in the developer console.",
                "4. Advise client that HTTP endpoints are disabled, and all API calls must go over HTTPS."
            ]
        elif any(w in raw_lower for w in ["ssl", "dns", "domain", "cname", "a record"]):
            issue = "Domain Mapping: Custom domain DNS validation or SSL renewal failure."
            steps.append("Scanned network parameters. Checked ssl_certificates.md and domain_mapping.md.")
            rec = [
                "1. Query client's DNS records using dig/nslookup to ensure A record points to 76.76.21.21.",
                "2. Verify if CNAME points correctly to app-name.cloudflow.app.",
                "3. Check for ACME challenge blocking: Ensure path '/.well-known/acme-challenge/' is not blocked by client's firewall.",
                "4. Re-run Let's Encrypt renewal loop manually."
            ]
        else:
            steps.append("Classified client question. Scanned standard SaaS manuals.")
            rec = [
                "1. Review full rolling chat history between user and AI chatbot.",
                "2. Look up client's account metadata in the support dashboard.",
                "3. Reach out to customer directly to coordinate manual troubleshooting."
            ]
            
        return {
            "timestamp": t,
            "persona": pers,
            "confidence": conf,
            "issue_summary": issue,
            "conversation_history": tx,
            "documents_used": docs,
            "attempted_steps": steps,
            "recommended_next_steps": rec,
            "escalation_reason": reason
        }

def re_search_word(word: str, text: str) -> bool:
    pattern = r'\b' + re.escape(word) + r'\b'
    return bool(re.search(pattern, text))

