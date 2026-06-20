import os
import uuid
import json
import sys
from datetime import datetime

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.config import Config, VECTOR_STORE_DIR
from src.database import DatabaseManager
from src.conversation import ConversationContext
from src.persona_detector import PersonaDetector
from src.rag_pipeline import retrieve_context
from src.response_generator import ResponseGenerator
from src.escalation_manager import EscalationManager

def print_separator():
    print("\n" + "=" * 60 + "\n")

def show_cli_analytics(db: DatabaseManager):
    print_separator()
    print("           📊 CLOUDFLOW SUPPORT BOT ANALYTICS")
    print_separator()
    st = db.get_analytics()
    print(f"Total Conversations:   {st['total_sessions']}")
    print(f"Human Escalated:      {st['escalated_count']} sessions ({st['escalation_rate']*100:.1f}%)")
    print(f"Resolved/Self-Serve:  {st['resolved_count']} sessions")
    
    print("\nSentiment Profile:")
    for sent, count in st['sentiment_distribution'].items():
        print(f"  - {sent:10}: {count} messages")
        
    print("\nCustomer Persona Profile:")
    for persona, count in st['persona_distribution'].items():
        print(f"  - {persona:20}: {count} customer turns")
        
    print("\nHelpfulness Feedback Rating:")
    up = st['feedback_scores'].get('thumbs_up', 0)
    down = st['feedback_scores'].get('thumbs_down', 0)
    tot = up + down
    if tot > 0:
        pct = (up / tot) * 100
        print(f"  - 👍 Helpful:      {up} ({pct:.1f}%)")
        print(f"  - 👎 Not Helpful:  {down} ({100-pct:.1f}%)")
    else:
        print("  - No feedback collected yet.")
    print_separator()

def run_cli():
    db = DatabaseManager()
    
    print_separator()
    print("       🤖 Welcome to the Persona-Adaptive Support Agent CLI")
    print("                   Powered by CloudFlow RAG")
    print_separator()
    
    gk = Config.get_api_key("gemini")
    ok = Config.get_api_key("openai")
    
    prov = "gemini"
    if not gk and not ok:
        print("⚠️  No Gemini or OpenAI API keys found in your environment.")
        print("💡 The chatbot will run using LOCAL FALLBACK engines:")
        print("   - Persona/Sentiment: Rule-based keyword engine")
        print("   - Embeddings: Local CPU sentence-transformers or Local Hashing Vectorizer")
        print("   - Response Generation: Grounded document content tone-mapping templates")
        print_separator()
    elif gk:
        print("✅ Gemini API Key detected. Using Gemini as the LLM provider.")
        prov = "gemini"
    else:
        print("✅ OpenAI API Key detected. Using OpenAI as the LLM provider.")
        prov = "openai"
        
    if not os.path.exists(VECTOR_STORE_DIR) or not os.listdir(VECTOR_STORE_DIR):
        print("💿 FAISS Index not found. Triggering automated knowledge base ingestion...")
        from ingest import run_ingestion
        run_ingestion(provider=prov)
        print_separator()

    sid = str(uuid.uuid4())
    ctx = ConversationContext()
    det = PersonaDetector(provider=prov)
    resp = ResponseGenerator(provider=prov)
    esc = EscalationManager(provider=prov)
    
    print(f"New Support Session Started. Session ID: {sid}")
    print("Type your message to chat. Other commands:")
    print("  `/reset`     - Start a new clean session")
    print("  `/analytics` - View customer statistics and feedback rates")
    print("  `/exit`      - Exit the application")
    print_separator()
    
    while True:
        try:
            inp = input("\n👤 Customer: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nExiting. Goodbye!")
            break
            
        if not inp:
            continue
            
        if inp.lower() == '/exit':
            print("Exiting support session. Goodbye!")
            break
            
        if inp.lower() == '/reset':
            sid = str(uuid.uuid4())
            ctx.clear()
            print_separator()
            print(f"🔄 Session reset. New Session ID: {sid}")
            print_separator()
            continue
            
        if inp.lower() == '/analytics':
            show_cli_analytics(db)
            continue
            
        hist_str = ctx.get_context_string()
        an = det.detect(inp, context_string=hist_str)
        
        print(f"\n⚙️  [Agent Diagnostic - Persona: {an.persona} ({an.confidence:.2f}) | Sentiment: {an.sentiment} (Score: {an.sentiment_score:.2f}) | Emotions: {', '.join(an.emotions)}]")
        print(f"    Reasoning: {an.reasoning}")
        
        chunks, low_chunks, mc = retrieve_context(inp, provider=prov)
        
        should_esc, esc_reason = esc.check_escalation(
            user_message=inp,
            history=ctx.history,
            max_confidence=mc,
            retrieved_chunks=chunks,
            current_sentiment=an.sentiment
        )
        
        if should_esc:
            summary = esc.generate_handoff_summary(
                session_id=sid,
                last_message=inp,
                persona=an.persona,
                confidence=an.confidence,
                history=ctx.history,
                high_conf_docs=chunks,
                low_conf_docs=low_chunks,
                escalation_reason=esc_reason
            )
            
            db.update_session_status(sid, escalated=True, persona=an.persona)
            
            print("\n🚨 " + "!"*15 + " HUMAN ESCALATION REQUIRED " + "!"*15)
            print(f"Reason: {esc_reason}")
            print("-" * 57)
            print("Structured Hand-off Summary JSON:")
            print(json.dumps(summary, indent=2))
            print("🚨 " + "!"*57 + "\n")
            
            db.log_message(
                session_id=sid,
                role="user",
                content=inp,
                persona=an.persona,
                sentiment=an.sentiment,
                confidence=an.confidence,
                retrieved_docs=chunks,
                escalated=True
            )
            
            choice = input("Option: Type `/reset` to start a new chat, `/exit` to quit, or hit Enter to continue typing: ").strip()
            if choice.lower() == '/reset':
                sid = str(uuid.uuid4())
                ctx.clear()
                print(f"🔄 Session reset. New Session ID: {sid}")
                print_separator()
            elif choice.lower() == '/exit':
                break
            continue
            
        res_txt = resp.generate(
            query=inp,
            chunks=chunks,
            persona=an.persona,
            context_string=hist_str
        )
        
        print(f"\n🤖 Agent ({an.persona}): {res_txt}\n")
        
        if chunks:
            print("Citations / Sources used:")
            for chunk in chunks:
                loc = f"page {chunk['page']}" if chunk.get("page") else f"section '{chunk.get('section')}'"
                print(f"  - [{chunk['source']} - {loc}] (Similarity: {chunk['confidence']:.2f})")
                
        msg_id = db.log_message(
            session_id=sid,
            role="user",
            content=inp,
            persona=an.persona,
            sentiment=an.sentiment,
            confidence=an.confidence,
            retrieved_docs=chunks,
            escalated=False
        )
        
        assistant_msg_id = db.log_message(
            session_id=sid,
            role="assistant",
            content=res_txt,
            persona=an.persona,
            retrieved_docs=chunks,
            escalated=False
        )
        
        ctx.add_turn(
            user_msg=inp,
            assistant_msg=res_txt,
            metadata={"persona": an.persona, "sentiment": an.sentiment}
        )
        
        feedback = input("\nWas this response helpful? (y/n/skip): ").strip().lower()
        if feedback in ['y', 'yes', 'n', 'no']:
            rating = "thumbs_up" if feedback in ['y', 'yes'] else "thumbs_down"
            comment = None
            if rating == "thumbs_down":
                comment = input("What could we have done better? ").strip()
            db.add_feedback(assistant_msg_id, sid, rating, comment)
            print("Thank you for your feedback!")

if __name__ == "__main__":
    run_cli()
