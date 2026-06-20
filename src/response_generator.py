import os
from typing import List, Dict, Any
from src.config import Config

def rule_based_fallback_response(q: str, docs: List[Dict[str, Any]], pers: str) -> str:
    if not docs:
        return (
            "I apologize, but I am unable to locate information in our knowledge base "
            "to address your request. I have flagged this issue for immediate human support escalation."
        )
        
    top = docs[0]
    txt = top["content"]
    src = top["source"]
    loc = f"page {top['page']}" if top.get("page") else f"section '{top.get('section')}'"
    
    if pers == "Technical Expert":
        out = (
            f"### Technical Resolution Details (Source: {src}, {loc})\n\n"
            f"Here is the technical documentation regarding your query:\n\n"
            f"```text\n{txt}\n```\n\n"
            f"**Recommended Action Plan:**\n"
            f"1. Verify your configuration settings match the specifications above.\n"
            f"2. Inspect your application logs to verify these endpoints and parameters.\n"
            f"3. Re-run your tests. If errors persist, please provide specific log traces."
        )
    elif pers == "Frustrated User":
        out = (
            f"I completely understand how frustrating this must be, and I am here to help you get this resolved! "
            f"I have looked up our support records ({src}) for you. Here is the clear path to fix this:\n\n"
            f"{txt}\n\n"
            f"Please try these steps, and don't worry—if this doesn't resolve it, I will escalate this to our senior engineering team immediately to investigate further for you. "
            f"Let me know how it goes!"
        )
    elif pers == "Business Executive":
        out = (
            f"**Operational Resolution Summary** (Reference: {src})\n\n"
            f"According to CloudFlow documentation, the resolution pathway is as follows:\n\n"
            f"> {txt[:300]}...\n\n"
            f"**Business Impact & Timeline:**\n"
            f"- **System Impact:** Low/Medium operational footprint.\n"
            f"- **Resolution Guidance:** Follow standard setup protocols in the referenced document.\n"
            f"- **Action Required:** Pass these directions to your deployment team to run the configuration update."
        )
    else:
        out = f"According to our documentation ({src}):\n\n{txt}"
        
    return out


class ResponseGenerator:
    def __init__(self, provider: str = None, api_key: str = None):
        self.prov = provider or Config.DEFAULT_PROVIDER
        self.key = api_key or Config.get_api_key(self.prov)
        
    def generate(self, query: str, chunks: List[Dict[str, Any]], persona: str, context_string: str = "") -> str:
        q, docs, pers, ctx_str = query, chunks, persona, context_string
        if not self.key:
            return rule_based_fallback_response(q, docs, pers)
            
        if not docs:
            return (
                "I apologize, but I am unable to locate information in our knowledge base "
                "to address your request. I have flagged this issue for immediate human support escalation."
            )
            
        parts = []
        for c in docs:
            loc = f"page {c['page']}" if c.get("page") else (f"section '{c['section']}'" if c.get("section") else "unknown")
            parts.append(
                f"Document: {c['source']}\n"
                f"Location: {loc}\n"
                f"Content: {c['content']}"
            )
        ctx = "\n\n---\n\n".join(parts)
        
        base_p = (
            "You are a helpful customer support agent for the CloudFlow hosting and DevOps platform.\n"
            "You MUST generate your response ONLY from the provided retrieved documents.\n"
            "If the answer to the customer's query cannot be found in the retrieved documents, "
            "you MUST reply EXACTLY with this sentence:\n"
            "\"I apologize, but I am unable to locate information in our knowledge base to address your request. "
            "I have flagged this issue for immediate human support escalation.\"\n"
            "Do NOT make up any facts or reference external information. Grounding is strictly enforced."
        )
        
        pers_p = {
            "Technical Expert": (
                "The customer is a Technical Expert. Your tone should be: DETAILED, DIRECT, and HIGHLY TECHNICAL.\n"
                "Include root cause analysis descriptions, error code lists, API structures, step-by-step terminal instructions, "
                "or configuration blocks from the documents where applicable. Do not skip technical details."
            ),
            "Frustrated User": (
                "The customer is a Frustrated User. Your tone should be: HIGHLY EMPATHETIC, REASSURING, and CALMING.\n"
                "Acknowledge their problem, apologize for the inconvenience, and use simple, non-jargon language.\n"
                "Provide a clear, simple bullet-pointed action plan. Keep it simple and focus on resolving the issue quickly."
            ),
            "Business Executive": (
                "The customer is a Business Executive. Your tone should be: CONCISE, OUTCOME-FOCUSED, and HIGHLY PROFESSIONAL.\n"
                "Avoid deep technical jargon or config files. Summarize the solution's business impact and estimated resolution timeline.\n"
                "Use bullet points for readability and focus on how this affects operations or SLA policies."
            )
        }
        
        inst = pers_p.get(pers, pers_p["Technical Expert"])
        sys_p = f"{base_p}\n\n{inst}"
        
        u_content = f"Retrieved Documents Context:\n{ctx}\n\nCustomer Query: \"{q}\"\n\nProvide your grounded response:"
        if ctx_str:
            u_content = (
                f"Retrieved Documents Context:\n{ctx}\n\n"
                f"Conversation History:\n{ctx_str}\n\n"
                f"Customer Query: \"{q}\"\n\n"
                f"Provide your grounded response:"
            )
            
        try:
            if self.prov.lower() == "gemini":
                from langchain_google_genai import ChatGoogleGenerativeAI
                llm = ChatGoogleGenerativeAI(
                    model=Config.DEFAULT_GEMINI_MODEL,
                    google_api_key=self.key,
                    temperature=0.2
                )
            elif self.prov.lower() == "openai":
                from langchain_openai import ChatOpenAI
                llm = ChatOpenAI(
                    model=Config.DEFAULT_OPENAI_MODEL,
                    openai_api_key=self.key,
                    temperature=0.2
                )
            else:
                raise ValueError("Unknown provider")
                
            res = llm.invoke([
                ("system", sys_p),
                ("user", u_content)
            ])
            return res.content.strip()
        except Exception as e:
            print(f"LLM generation error: {e}")
            return rule_based_fallback_response(q, docs, pers)

