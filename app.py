import os
import uuid
import glob
from datetime import datetime
import pandas as pd
import plotly.express as px
import streamlit as st
import sys
from pypdf import PdfReader

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.config import Config, VECTOR_STORE_DIR, DATA_DIR
from src.database import DatabaseManager
from src.conversation import ConversationContext
from src.persona_detector import PersonaDetector
from src.rag_pipeline import retrieve_context
from src.response_generator import ResponseGenerator
from src.escalation_manager import EscalationManager
from ingest import run_ingestion

st.set_page_config(
    page_title="CloudFlow - Support AI Hub",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main-header {
        font-size: 38px;
        font-weight: 800;
        background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 20px;
    }
    
    .badge-tech {
        background-color: #EBF8FF;
        color: #2B6CB0;
        border: 1px solid #BEE3F8;
        padding: 4px 10px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 12px;
        display: inline-block;
    }
    .badge-frustrated {
        background-color: #FFF5F5;
        color: #C53030;
        border: 1px solid #FED7D7;
        padding: 4px 10px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 12px;
        display: inline-block;
    }
    .badge-exec {
        background-color: #FEFCBF;
        color: #744210;
        border: 1px solid #FEFCBF;
        padding: 4px 10px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 12px;
        display: inline-block;
    }
    
    .badge-pos {
        background-color: #F0FDF4;
        color: #166534;
        border: 1px solid #BBF7D0;
        padding: 4px 10px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 12px;
        display: inline-block;
    }
    .badge-neg {
        background-color: #FEF2F2;
        color: #991B1B;
        border: 1px solid #FEE2E2;
        padding: 4px 10px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 12px;
        display: inline-block;
    }
    .badge-neu {
        background-color: #F9FAFB;
        color: #374151;
        border: 1px solid #E5E7EB;
        padding: 4px 10px;
        border-radius: 12px;
        font-weight: 600;
        font-size: 12px;
        display: inline-block;
    }
    
    .metric-card {
        background: white;
        padding: 20px;
        border-radius: 12px;
        box-shadow: 0 4px 6px -1px rgba(0,0,0,0.1), 0 2px 4px -1px rgba(0,0,0,0.06);
        border: 1px solid #F1F5F9;
        text-align: center;
    }
</style>
""", unsafe_allow_html=True)

class RateLimiter:
    def __init__(self, max_requests=10, time_window_seconds=60):
        self.max_requests = max_requests
        self.time_window = time_window_seconds
        if "rate_requests" not in st.session_state:
            st.session_state.rate_requests = []

    def is_rate_limited(self) -> bool:
        now = datetime.now()
        st.session_state.rate_requests = [
            req for req in st.session_state.rate_requests
            if (now - req).total_seconds() < self.time_window
        ]
        if len(st.session_state.rate_requests) >= self.max_requests:
            return True
        st.session_state.rate_requests.append(now)
        return False


def init_session_state():
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())
    if "conversation_context" not in st.session_state:
        st.session_state.conversation_context = ConversationContext()
    if "escalated" not in st.session_state:
        st.session_state.escalated = False
    if "handoff_summary" not in st.session_state:
        st.session_state.handoff_summary = None
    if "db" not in st.session_state:
        st.session_state.db = DatabaseManager()
    if "rate_limiter" not in st.session_state:
        st.session_state.rate_limiter = RateLimiter(max_requests=15, time_window_seconds=60)


def trigger_session_reset():
    st.session_state.messages = []
    st.session_state.session_id = str(uuid.uuid4())
    st.session_state.conversation_context.clear()
    st.session_state.escalated = False
    st.session_state.handoff_summary = None
    st.toast("Session reset successfully!", icon="🔄")


init_session_state()
db = st.session_state.db

with st.sidebar:
    st.markdown("### 🛠️ Configuration & Models")
    provider_select = st.selectbox(
        "LLM Provider",
        ["Gemini (Recommended)", "OpenAI"],
        index=0
    )
    provider = "gemini" if "Gemini" in provider_select else "openai"
    if provider == "gemini":
        default_key = Config.get_api_key("gemini")
        api_key_input = st.text_input("Gemini API Key", value=default_key, type="password", help="If left blank, rule-based fallback classification and local grounding templates are used.")
    else:
        default_key = Config.get_api_key("openai")
        api_key_input = st.text_input("OpenAI API Key", value=default_key, type="password", help="If left blank, rule-based fallback classification and local grounding templates are used.")

    st.divider()
    st.markdown("### ⚙️ RAG & Escalation Limits")
    with st.expander("Adjust Thresholds"):
        retrieval_k = st.slider("Top-k retrieved chunks", min_value=1, max_value=5, value=Config.RETRIEVAL_TOP_K)
        conf_threshold = st.slider("Retrieval confidence limit", min_value=0.0, max_value=1.0, value=Config.RETRIEVAL_CONFIDENCE_THRESHOLD, step=0.05)
        frust_threshold = st.slider("User frustration limit", min_value=0.0, max_value=1.0, value=Config.FRUSTRATION_THRESHOLD, step=0.05)
        Config.RETRIEVAL_TOP_K = retrieval_k
        Config.RETRIEVAL_CONFIDENCE_THRESHOLD = conf_threshold
        Config.FRUSTRATION_THRESHOLD = frust_threshold

    st.button("🔄 Clear & Reset Chat", on_click=trigger_session_reset, width='stretch')
    if st.button("📥 Export Chat Transcript", width='stretch'):
        if st.session_state.messages:
            transcript = []
            for msg in st.session_state.messages:
                role = "Customer" if msg["role"] == "user" else "Agent"
                transcript.append(f"{role}: {msg['content']}")
                if msg["role"] == "user" and "metadata" in msg:
                    meta = msg["metadata"]
                    transcript.append(f"  [Diagnostics - Persona: {meta['persona']} (Confidence: {meta.get('confidence', 0.0):.2f}) | Sentiment: {meta['sentiment']} (Score: {meta.get('sentiment_score', 0.5):.2f}) | Emotions: {', '.join(meta.get('emotions', []))} | Reasoning: {meta.get('reasoning', '')}]")
            st.download_button(
                label="Click here to download",
                data="\n".join(transcript),
                file_name=f"chat_transcript_{st.session_state.session_id}.txt",
                mime="text/plain",
                width='stretch'
            )
        else:
            st.info("No messages in chat to export.")

    st.divider()
    st.markdown("### 🩺 System Status")
    status_col1, status_col2 = st.columns(2)
    with status_col1:
        if api_key_input:
            st.success("API Mode Active")
        else:
            st.warning("Offline Mode")
    with status_col2:
        vector_exists = os.path.exists(VECTOR_STORE_DIR) and len(os.listdir(VECTOR_STORE_DIR)) > 0
        if vector_exists:
            st.success("RAG Index Load")
        else:
            st.error("RAG Not Ingested")

    st.caption(f"Session ID: {st.session_state.session_id}")

detector = PersonaDetector(provider=provider, api_key=api_key_input)
responder = ResponseGenerator(provider=provider, api_key=api_key_input)
escalator = EscalationManager(provider=provider, api_key=api_key_input)

st.markdown("<div class='main-header'>Persona-Adaptive Customer Support Agent</div>", unsafe_allow_html=True)
st.markdown("An intelligent chatbot that adapts its response style, tracks customer frustration, and issues human support handoff summaries when escalation triggers.")

tab_chat, tab_analytics, tab_kb = st.tabs([
    "💬 Live Support Chat",
    "📊 Analytics Dashboard",
    "📚 Knowledge Base Manager"
])

with tab_chat:
    for idx, msg in enumerate(st.session_state.messages):
        if msg["role"] == "user":
            with st.chat_message("user"):
                st.write(msg["content"])
                meta = msg.get("metadata", {})
                if meta:
                    p_class = "badge-tech" if meta["persona"] == "Technical Expert" else ("badge-frustrated" if meta["persona"] == "Frustrated User" else "badge-exec")
                    s_class = "badge-pos" if meta["sentiment"] == "Positive" else ("badge-neg" if meta["sentiment"] == "Negative" else "badge-neu")
                    st.markdown(
                        f"<span class='{p_class}'>Persona: {meta['persona']}</span> "
                        f"<span class='{s_class}'>Sentiment: {meta['sentiment']}</span> "
                        f"<span style='font-size: 12px; color: #718096; margin-left: 8px;'>Confidence: {meta['confidence']:.2f}</span>",
                        unsafe_allow_html=True
                    )
                    with st.expander("🔍 Persona Triage & Sentiment Details"):
                        col_dia1, col_dia2 = st.columns(2)
                        with col_dia1:
                            st.markdown(f"**Triaging Confidence**: `{meta['confidence']:.2f}`")
                            st.markdown(f"**Emotions Detected**: `{', '.join(meta.get('emotions', ['Neutral']))}`")
                            st.markdown(f"**Reasoning**: {meta.get('reasoning', 'No reason provided')}")
                        with col_dia2:
                            st.markdown(f"**Sentiment Score**: `{meta.get('sentiment_score', 0.5):.2f}`")
                            frust_score = escalator.calculate_frustration_score(msg["content"], meta["sentiment"])
                            st.markdown(f"**Frustration Level**: `{frust_score:.2f}`")
                            if frust_score >= Config.FRUSTRATION_THRESHOLD:
                                st.markdown("⚠️ *Frustration level is above escalation threshold*")
        else:
            with st.chat_message("assistant"):
                st.write(msg["content"])
                high_chunks = msg.get("high_conf_chunks") or msg.get("chunks", [])
                low_chunks = msg.get("low_conf_chunks", [])
                if high_chunks or low_chunks:
                    with st.expander("📚 RAG Search Attempts & Diagnostic Citations"):
                        if high_chunks:
                            st.markdown("### 📚 Grounded Sources Used (High Confidence)")
                            for c in high_chunks:
                                ref_loc = f"page {c['page']}" if c.get("page") else f"section '{c.get('section')}'"
                                st.markdown(f"**Document**: `{c['source']}` | **Location**: `{ref_loc}` | **Confidence**: `{c['confidence']:.2f}`")
                                st.caption(f"Context Excerpt:\n{c['content']}")
                                st.divider()
                        if low_chunks:
                            st.markdown("### ⚠️ Low Confidence Matches (Ignored for response generation)")
                            for c in low_chunks:
                                ref_loc = f"page {c['page']}" if c.get("page") else f"section '{c.get('section')}'"
                                st.markdown(f"**Document**: `{c['source']}` | **Location**: `{ref_loc}` | **Confidence**: `{c['confidence']:.2f}` (Threshold: {Config.RETRIEVAL_CONFIDENCE_THRESHOLD:.2f})")
                                st.caption(f"Context Excerpt:\n{c['content']}")
                                st.divider()
                feedback_key = f"fb_{msg.get('msg_id')}_{idx}"
                col_fb1, col_fb2, _ = st.columns([0.15, 0.15, 0.7])
                if f"submitted_{feedback_key}" not in st.session_state:
                    with col_fb1:
                        if st.button("👍 Helpful", key=f"up_{feedback_key}"):
                            db.add_feedback(msg["msg_id"], st.session_state.session_id, "thumbs_up")
                            st.session_state[f"submitted_{feedback_key}"] = True
                            st.toast("Thank you for your feedback!", icon="👍")
                            st.rerun()
                    with col_fb2:
                        if st.button("👎 Unhelpful", key=f"down_{feedback_key}"):
                            st.session_state[f"wants_comment_{feedback_key}"] = True
                    if st.session_state.get(f"wants_comment_{feedback_key}"):
                        comment = st.text_input("How could we improve?", key=f"input_{feedback_key}")
                        if st.button("Submit feedback", key=f"btn_{feedback_key}"):
                            db.add_feedback(msg["msg_id"], st.session_state.session_id, "thumbs_down", comment)
                            st.session_state[f"submitted_{feedback_key}"] = True
                            del st.session_state[f"wants_comment_{feedback_key}"]
                            st.toast("Thank you for your feedback!", icon="✉️")
                            st.rerun()
                else:
                    st.caption("Feedback logged. Thank you!")

    if st.session_state.escalated:
        st.error("🚨 THIS CONVERSATION HAS BEEN ESCALATED TO A HUMAN SUPPORT REPRESENTATIVE.")
        st.warning(f"**Escalation Reason**: {st.session_state.handoff_summary.get('escalation_reason', 'Not specified')}")
        st.markdown("### 🗒️ Human Support Handoff Summary")
        st.json(st.session_state.handoff_summary)
        st.divider()
        st.info("You can reset the session in the sidebar to start a new chat.")
    else:
        if user_prompt := st.chat_input("Enter your support query regarding CloudFlow..."):
            if st.session_state.rate_limiter.is_rate_limited():
                st.warning("⚠️ Request rate limit reached. Please wait 60 seconds before sending another message.")
                st.stop()
            hist_str = st.session_state.conversation_context.get_context_string()
            analysis = detector.detect(user_prompt, context_string=hist_str)
            chunks, low_chunks, max_confidence = retrieve_context(user_prompt, provider=provider, api_key=api_key_input)
            should_escalate, escalation_reason = escalator.check_escalation(
                user_message=user_prompt,
                history=st.session_state.conversation_context.history,
                max_confidence=max_confidence,
                retrieved_chunks=chunks,
                current_sentiment=analysis.sentiment
            )
            user_msg_id = db.log_message(
                session_id=st.session_state.session_id,
                role="user",
                content=user_prompt,
                persona=analysis.persona,
                sentiment=analysis.sentiment,
                confidence=analysis.confidence,
                retrieved_docs=chunks + low_chunks,
                escalated=should_escalate
            )
            st.session_state.messages.append({
                "role": "user",
                "content": user_prompt,
                "metadata": {
                    "persona": analysis.persona,
                    "sentiment": analysis.sentiment,
                    "sentiment_score": analysis.sentiment_score,
                    "emotions": analysis.emotions,
                    "confidence": analysis.confidence,
                    "reasoning": analysis.reasoning
                }
            })
            if should_escalate:
                summary = escalator.generate_handoff_summary(
                    session_id=st.session_state.session_id,
                    last_message=user_prompt,
                    persona=analysis.persona,
                    confidence=analysis.confidence,
                    history=st.session_state.conversation_context.history,
                    high_conf_docs=chunks,
                    low_conf_docs=low_chunks,
                    escalation_reason=escalation_reason
                )
                db.update_session_status(st.session_state.session_id, escalated=True, persona=analysis.persona)
                st.session_state.escalated = True
                st.session_state.handoff_summary = summary
                st.toast("Conversation escalated to human agent.", icon="🚨")
                st.rerun()
            else:
                with st.chat_message("assistant"):
                    with st.spinner("Writing response..."):
                        response_text = responder.generate(
                            query=user_prompt,
                            chunks=chunks,
                            persona=analysis.persona,
                            context_string=hist_str
                        )
                    st.write(response_text)
                assistant_msg_id = db.log_message(
                    session_id=st.session_state.session_id,
                    role="assistant",
                    content=response_text,
                    persona=analysis.persona,
                    retrieved_docs=chunks,
                    escalated=False
                )
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": response_text,
                    "high_conf_chunks": chunks,
                    "low_conf_chunks": low_chunks,
                    "msg_id": assistant_msg_id
                })
                st.session_state.conversation_context.add_turn(
                    user_msg=user_prompt,
                    assistant_msg=response_text,
                    metadata={"persona": analysis.persona, "sentiment": analysis.sentiment}
                )
                st.rerun()

with tab_analytics:
    st.header("📊 Application Analytics Dashboard")
    analytics = db.get_analytics()
    if analytics["total_sessions"] == 0:
        st.info("No logs present in database yet. Chat with the agent to populate analytics!")
    else:
        kpi_col1, kpi_col2, kpi_col3, kpi_col4 = st.columns(4)
        with kpi_col1:
            st.markdown(f"<div class='metric-card'><h4>Total Conversations</h4><h2>{analytics['total_sessions']}</h2></div>", unsafe_allow_html=True)
        with kpi_col2:
            st.markdown(f"<div class='metric-card'><h4>Escalation Rate</h4><h2>{analytics['escalation_rate']*100:.1f}%</h2></div>", unsafe_allow_html=True)
        with kpi_col3:
            st.markdown(f"<div class='metric-card'><h4>Human Escalations</h4><h2>{analytics['escalated_count']}</h2></div>", unsafe_allow_html=True)
        with kpi_col4:
            thumbs_up = analytics["feedback_scores"].get("thumbs_up", 0)
            thumbs_down = analytics["feedback_scores"].get("thumbs_down", 0)
            tot_fb = thumbs_up + thumbs_down
            rate_str = f"{(thumbs_up / tot_fb * 100):.1f}%" if tot_fb > 0 else "N/A"
            st.markdown(f"<div class='metric-card'><h4>Avg Helpfulness (Up/Down)</h4><h2>{rate_str}</h2><p>{tot_fb} feedbacks</p></div>", unsafe_allow_html=True)
        st.divider()
        chart_col1, chart_col2 = st.columns(2)
        with chart_col1:
            p_data = analytics["persona_distribution"]
            df_persona = pd.DataFrame({
                "Persona": list(p_data.keys()),
                "Count": list(p_data.values())
            })
            if df_persona["Count"].sum() > 0:
                fig_p = px.pie(df_persona, values="Count", names="Persona", title="Customer Persona Distribution", hole=0.4, color_discrete_sequence=px.colors.qualitative.Pastel)
                st.plotly_chart(fig_p, width='stretch')
            else:
                st.info("Insufficient message data to draw Persona distribution.")
        with chart_col2:
            s_data = analytics["sentiment_distribution"]
            df_sentiment = pd.DataFrame({
                "Sentiment": list(s_data.keys()),
                "Count": list(s_data.values())
            })
            if df_sentiment["Count"].sum() > 0:
                fig_s = px.pie(df_sentiment, values="Count", names="Sentiment", title="Customer Sentiment Profile", color_discrete_sequence=px.colors.qualitative.Safe)
                st.plotly_chart(fig_s, width='stretch')
            else:
                st.info("Insufficient message data to draw Sentiment distribution.")
        st.divider()
        st.markdown("### 📜 Escalation Logs")
        conn = db._conn()
        df_esc = pd.read_sql_query(
            "SELECT session_id, created_at, persona, topic FROM sessions WHERE escalated = 1 ORDER BY last_active DESC",
            conn
        )
        conn.close()
        if not df_esc.empty:
            df_esc.columns = ["Session ID", "Escalation Time", "Persona", "Subject Topic"]
            st.dataframe(df_esc, width='stretch')
        else:
            st.success("Hooray! No conversations have been escalated yet.")

with tab_kb:
    st.header("📚 Support Article Knowledge Base")
    st.write("Browse current support files, upload new documents, and trigger RAG vector indexing.")
    pdf_check_path = DATA_DIR / "cloudflow_billing_policy.pdf"
    if not pdf_check_path.exists():
        from utils.create_sample_pdf import create_billing_policy_pdf
        create_billing_policy_pdf(str(pdf_check_path))
    kb_files = glob.glob(str(DATA_DIR / "*"))
    col_kb1, col_kb2 = st.columns([0.6, 0.4])
    with col_kb1:
        st.markdown("### Current System Articles")
        for file_path in kb_files:
            filename = os.path.basename(file_path)
            size_kb = os.path.getsize(file_path) / 1024
            with st.expander(f"📄 {filename} ({size_kb:.1f} KB)"):
                if filename.endswith(".pdf"):
                    st.caption("PDF Binary Document. Below is extracted page text:")
                    try:
                        reader = PdfReader(file_path)
                        for page_idx, page in enumerate(reader.pages[:2], 1):
                            st.markdown(f"**Page {page_idx}**:")
                            st.write(page.extract_text()[:400] + "...")
                        if len(reader.pages) > 2:
                            st.caption(f"+ {len(reader.pages)-2} more pages in document.")
                    except Exception as e:
                        st.error(f"Error reading PDF content: {e}")
                else:
                    with open(file_path, "r", encoding="utf-8") as f:
                        content = f.read()
                        st.text_area(label="Content View", value=content[:600] + ("..." if len(content) > 600 else ""), height=180, disabled=True, label_visibility="collapsed")
    with col_kb2:
        st.markdown("### 📥 Add & Index Documents")
        uploaded_file = st.file_uploader(
            "Upload new documentation (PDF, TXT, MD)",
            type=["pdf", "txt", "md"]
        )
        if uploaded_file:
            os.makedirs(DATA_DIR, exist_ok=True)
            save_path = DATA_DIR / uploaded_file.name
            with open(save_path, "wb") as f:
                f.write(uploaded_file.getbuffer())
            st.success(f"Saved file '{uploaded_file.name}' to data folder!")
            st.toast("New file saved. Re-index needed.", icon="📥")
        st.divider()
        st.markdown("### ⚡ Re-Index Database")
        st.write("Generates text chunks and updates the local FAISS index with new documentation contents.")
        if st.button("🔥 Re-Index Vector Store", width='stretch'):
            with st.spinner("Reading articles and generating embeddings..."):
                try:
                    run_ingestion(provider=provider, api_key=api_key_input)
                    st.success("Vector DB Ingestion Completed! Index successfully refreshed.")
                    st.toast("FAISS Vector Index Refreshed!", icon="🔥")
                except Exception as e:
                    st.error(f"Ingestion failed: {e}")
