"""
Raya Islamic Agent — Streamlit UI

Layout:
  Left column  : chat interface
  Right column : live trace panel (tool calls, inputs, results)

Run with:  streamlit run app.py
"""

import json
import os
import streamlit as st
from agent import run_agent, AgentTrace, ToolCall

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Raya — Islamic Agent",
    page_icon="☪️",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Minimal styling
# ---------------------------------------------------------------------------

st.markdown("""
<style>
.trace-box {
    background: #f8f9fa;
    border: 1px solid #dee2e6;
    border-radius: 8px;
    padding: 12px 16px;
    margin-bottom: 10px;
    font-family: monospace;
    font-size: 0.82em;
}
.trace-tool-name {
    color: #0d6efd;
    font-weight: bold;
    font-size: 0.95em;
}
.trace-error {
    color: #dc3545;
    font-weight: bold;
}
.trace-success {
    color: #198754;
    font-weight: bold;
}
.user-bubble {
    background: #0d6efd;
    color: white;
    padding: 10px 14px;
    border-radius: 16px 16px 4px 16px;
    margin: 6px 0;
    max-width: 85%;
    margin-left: auto;
}
.assistant-bubble {
    background: #f1f3f5;
    color: #212529;
    padding: 10px 14px;
    border-radius: 16px 16px 16px 4px;
    margin: 6px 0;
    max-width: 85%;
}
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------

if "messages" not in st.session_state:
    st.session_state.messages = []  # list of {role, content}
if "traces" not in st.session_state:
    st.session_state.traces = []    # list of AgentTrace
if "api_key" not in st.session_state:
    st.session_state.api_key = os.environ.get("GROQ_API_KEY", "")

# ---------------------------------------------------------------------------
# Sidebar — API key + info
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("☪️ Raya Agent")
    st.caption("Islamic utility assistant — ZaryahPlus")
    st.divider()

    api_key_input = st.text_input(
        "Groq API Key",
        value=st.session_state.api_key,
        type="password",
        help="Get your key from console.groq.com. Or set GROQ_API_KEY env var.",
    )
    if api_key_input:
        st.session_state.api_key = api_key_input

    st.divider()
    st.markdown("**Available tools**")
    st.markdown("""
- 🕌 **Zakat Calculator** — compute zakatable assets
- 🕐 **Prayer Times** — live times by city
- 📅 **Date Converter** — Hijri ↔ Gregorian
- 📖 **Reference Lookup** — Quran verse or hadith
""")

    st.divider()
    st.markdown("**Try these:**")
    examples = [
        "I have 8 lakh in savings and 50g of gold. How much Zakat do I owe, and what's today's date in Hijri?",
        "What are the prayer times in Chennai today?",
        "Give me a hadith on the importance of honesty.",
        "What is Surah Al-Fatiha Ayah 1?",
        "Convert 1 Muharram 1447 to Gregorian.",
    ]
    for ex in examples:
        if st.button(ex[:60] + "…" if len(ex) > 60 else ex, key=ex):
            st.session_state._pending_input = ex

    if st.button("🗑️ Clear conversation"):
        st.session_state.messages = []
        st.session_state.traces = []
        st.rerun()

# ---------------------------------------------------------------------------
# Main layout — chat | trace
# ---------------------------------------------------------------------------

col_chat, col_trace = st.columns([3, 2])

# ── Chat column ─────────────────────────────────────────────────────────────
with col_chat:
    st.subheader("Chat")

    chat_container = st.container()

    with chat_container:
        for msg in st.session_state.messages:
            if msg["role"] == "user":
                st.markdown(
                    f'<div class="user-bubble">{msg["content"]}</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f'<div class="assistant-bubble">{msg["content"]}</div>',
                    unsafe_allow_html=True,
                )

    # Input area
    pending = getattr(st.session_state, "_pending_input", None)
    user_input = st.chat_input("Ask Raya…", key="chat_input")

    if pending:
        user_input = pending
        del st.session_state._pending_input

    if user_input:
        if not st.session_state.api_key:
            st.error("Please enter your Groq API key in the sidebar.")
            st.stop()

        # Add user message
        st.session_state.messages.append({"role": "user", "content": user_input})

        # Run agent
        with st.spinner("Raya is thinking…"):
            try:
                trace = run_agent(user_input, st.session_state.api_key)
            except Exception as exc:
                trace = None
                error_msg = f"Agent error: {str(exc)}"
                st.session_state.messages.append({"role": "assistant", "content": error_msg})

        if trace:
            st.session_state.messages.append({"role": "assistant", "content": trace.final_answer})
            st.session_state.traces.append(trace)

        st.rerun()

# ── Trace column ─────────────────────────────────────────────────────────────
with col_trace:
    st.subheader("Agent Trace")

    if not st.session_state.traces:
        st.info("Traces will appear here after each agent run.")
    else:
        # Show the most recent trace prominently, then older ones collapsed
        for i, trace in enumerate(reversed(st.session_state.traces)):
            label = f"Run {len(st.session_state.traces) - i}: \"{trace.user_message[:45]}…\""
            is_latest = i == 0

            with st.expander(label, expanded=is_latest):
                st.markdown(f"**User:** {trace.user_message}")
                st.markdown(
                    f"**Turns:** {trace.total_turns} &nbsp;|&nbsp; "
                    f"**Stop reason:** `{trace.stopped_reason}` &nbsp;|&nbsp; "
                    f"**Tool calls:** {len(trace.tool_calls)}"
                )
                st.divider()

                if not trace.tool_calls:
                    st.markdown("_No tools were called — model answered from knowledge._")
                else:
                    for j, tc in enumerate(trace.tool_calls, 1):
                        status_label = (
                            '<span class="trace-error">✗ ERROR</span>'
                            if tc.error
                            else '<span class="trace-success">✓ OK</span>'
                        )
                        st.markdown(
                            f'<div class="trace-box">'
                            f'<span class="trace-tool-name">Tool {j}: {tc.tool_name}</span> '
                            f'&nbsp;{status_label} &nbsp;<small>({tc.duration_ms}ms)</small><br><br>'
                            f'<b>Inputs:</b><br><pre>{json.dumps(tc.inputs, indent=2)}</pre>'
                            f'<b>Result:</b><br><pre>{json.dumps(tc.result, indent=2, ensure_ascii=False)}</pre>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )

                st.divider()
                st.markdown("**Final answer:**")
                st.markdown(trace.final_answer)