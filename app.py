"""Streamlit frontend — redesigned with modern dark UI."""
import re
import time
import streamlit as st


def _md_to_html(md: str) -> str:
    """Convert markdown to HTML for rendering inside the styled report-body div."""
    try:
        import markdown
        return markdown.markdown(md, extensions=["tables", "fenced_code", "nl2br"])
    except ImportError:
        return f"<pre style='white-space:pre-wrap'>{md}</pre>"

st.set_page_config(
    page_title="Research System",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=Playfair+Display:wght@600;700&display=swap');

*, *::before, *::after { box-sizing: border-box; }

html, body, .stApp {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    background-color: #07090F !important;
    color: #E2E8F0 !important;
}

/* Hide Streamlit chrome */
#MainMenu, footer { visibility: hidden; }
.stDeployButton { display: none !important; }
[data-testid="collapsedControl"] { color: #4B5563 !important; }

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: #0D1117; }
::-webkit-scrollbar-thumb { background: #1F2937; border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: #374151; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: #0D1117 !important;
    border-right: 1px solid #161D2B !important;
}
[data-testid="stSidebar"] h3 {
    color: #F1F5F9 !important;
    font-size: 0.8rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
}
[data-testid="stSidebar"] p, [data-testid="stSidebar"] li {
    color: #64748B !important;
    font-size: 0.82rem !important;
    line-height: 1.7 !important;
}
[data-testid="stSidebar"] code {
    background: #161D2B !important;
    color: #818CF8 !important;
    border-radius: 4px !important;
    padding: 1px 5px !important;
    font-size: 0.78rem !important;
}

/* ── Text area ── */
[data-testid="stTextArea"] label {
    color: #475569 !important;
    font-size: 0.72rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.1em !important;
    text-transform: uppercase !important;
}
[data-testid="stTextArea"] textarea {
    background: #0D1117 !important;
    border: 1.5px solid #1E2A3B !important;
    border-radius: 14px !important;
    color: #E2E8F0 !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 1.02rem !important;
    padding: 1rem 1.2rem !important;
    transition: border-color 0.2s, box-shadow 0.2s !important;
    resize: none !important;
    line-height: 1.6 !important;
}
[data-testid="stTextArea"] textarea:focus {
    border-color: #6366F1 !important;
    box-shadow: 0 0 0 3px rgba(99,102,241,0.12) !important;
    outline: none !important;
}
[data-testid="stTextArea"] textarea::placeholder { color: #2D3A4A !important; }

/* ── Primary + form-submit button ── */
.stButton > button[kind="primary"],
[data-testid="stFormSubmitButton"] > button {
    background: linear-gradient(135deg, #6366F1 0%, #7C3AED 100%) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 10px !important;
    padding: 0.6rem 2.2rem !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 0.9rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.02em !important;
    box-shadow: 0 2px 16px rgba(99,102,241,0.3) !important;
    transition: all 0.2s !important;
}
.stButton > button[kind="primary"]:hover,
[data-testid="stFormSubmitButton"] > button:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 6px 24px rgba(99,102,241,0.45) !important;
}
.stButton > button[kind="primary"]:disabled,
[data-testid="stFormSubmitButton"] > button:disabled {
    opacity: 0.35 !important;
    transform: none !important;
    box-shadow: none !important;
}

/* ── Example chip buttons (secondary) ── */
.stButton > button[kind="secondary"] {
    background: #0D1117 !important;
    color: #64748B !important;
    border: 1px solid #1E2A3B !important;
    border-radius: 999px !important;
    font-size: 0.78rem !important;
    font-weight: 500 !important;
    padding: 0.3rem 0.6rem !important;
    transition: all 0.15s !important;
}
.stButton > button[kind="secondary"]:hover {
    border-color: #6366F1 !important;
    color: #A5B4FC !important;
    background: #111827 !important;
}

/* ── Text input (form query box) ── */
[data-testid="stTextInput"] label {
    color: #475569 !important;
    font-size: 0.72rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.1em !important;
    text-transform: uppercase !important;
}
[data-testid="stTextInput"] input {
    background: #0D1117 !important;
    border: 1.5px solid #1E2A3B !important;
    border-radius: 14px !important;
    color: #E2E8F0 !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 1.02rem !important;
    padding: 0.9rem 1.2rem !important;
    height: auto !important;
}
[data-testid="stTextInput"] input:focus {
    border-color: #6366F1 !important;
    box-shadow: 0 0 0 3px rgba(99,102,241,0.12) !important;
}
[data-testid="stTextInput"] input::placeholder { color: #2D3A4A !important; }

/* ── Popover (Download menu) ── */
[data-testid="stPopover"] > button {
    background: linear-gradient(135deg, #6366F1 0%, #7C3AED 100%) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 9px !important;
    font-size: 0.85rem !important;
    font-weight: 600 !important;
    box-shadow: 0 2px 12px rgba(99,102,241,0.28) !important;
}
[data-testid="stPopover"] > button:hover { transform: translateY(-1px) !important; }

/* ── Secondary / download buttons ── */
[data-testid="stDownloadButton"] > button {
    background: #0D1117 !important;
    color: #94A3B8 !important;
    border: 1px solid #1E2A3B !important;
    border-radius: 9px !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 0.82rem !important;
    font-weight: 500 !important;
    transition: all 0.15s !important;
}
[data-testid="stDownloadButton"] > button:hover {
    background: #161D2B !important;
    border-color: #6366F1 !important;
    color: #E2E8F0 !important;
}

/* ── Toggle ── */
[data-testid="stToggle"] label { color: #64748B !important; font-size: 0.85rem !important; }

/* ── Status widget ── */
[data-testid="stStatusWidget"] {
    background: #0D1117 !important;
    border: 1px solid #1E2A3B !important;
    border-radius: 12px !important;
    padding: 0.2rem 0 !important;
}

/* ── Metric ── */
[data-testid="metric-container"] {
    background: #0D1117 !important;
    border: 1px solid #1E2A3B !important;
    border-radius: 12px !important;
    padding: 1rem 1.2rem !important;
}
[data-testid="metric-container"] label { color: #475569 !important; font-size: 0.78rem !important; }
[data-testid="metric-container"] [data-testid="stMetricValue"] { color: #E2E8F0 !important; }

/* ── Report typography ── */
.report-body h1, .report-body h2, .report-body h3, .report-body h4 {
    font-family: 'Playfair Display', Georgia, serif !important;
    color: #F1F5F9 !important;
}
.report-body h1 { font-size: 1.9rem !important; margin-bottom: 1rem !important; }
.report-body h2 {
    font-size: 1.4rem !important;
    border-bottom: 1px solid #1E2A3B !important;
    padding-bottom: 0.5rem !important;
    margin-top: 2rem !important;
    margin-bottom: 0.8rem !important;
}
.report-body h3 { font-size: 1.1rem !important; margin-top: 1.4rem !important; color: #CBD5E1 !important; }
.report-body p { color: #94A3B8 !important; line-height: 1.8 !important; font-size: 0.96rem !important; margin-bottom: 0.8rem !important; }
.report-body ul, .report-body ol { color: #94A3B8 !important; line-height: 1.85 !important; padding-left: 1.4rem !important; }
.report-body li { margin-bottom: 0.3rem !important; }
.report-body a { color: #818CF8 !important; text-decoration: none !important; }
.report-body a:hover { text-decoration: underline !important; }
.report-body strong { color: #CBD5E1 !important; font-weight: 600 !important; }
.report-body table { width: 100% !important; border-collapse: collapse !important; margin: 1.2rem 0 !important; font-size: 0.88rem !important; }
.report-body th {
    background: #111827 !important;
    color: #94A3B8 !important;
    font-size: 0.72rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
    padding: 0.65rem 1rem !important;
    text-align: left !important;
    border-bottom: 1px solid #1E2A3B !important;
}
.report-body td { padding: 0.6rem 1rem !important; border-bottom: 1px solid #111827 !important; color: #94A3B8 !important; }
.report-body tr:hover td { background: #0D1117 !important; }

/* ── Divider ── */
hr { border: none !important; border-top: 1px solid #1E2A3B !important; margin: 1.5rem 0 !important; }

/* ── Alerts ── */
.stAlert { border-radius: 10px !important; }
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### How it works")
    st.markdown("""
1. **Orchestrator** analyzes your query and decomposes it into independent sub-questions
2. **Worker agents** search the web and extract findings *in parallel*
3. **Synthesis** merges all findings into one coherent draft
4. **Citation pass** attaches real source URLs to specific claims

Multi-agent beats single-agent only when tasks decompose into independent parallel threads — which research does perfectly.
    """)

    st.markdown("---")
    st.markdown("### Eval harness")
    st.markdown("Run the 20-question benchmark to get quantified multi- vs. single-agent quality scores:")
    st.code("python -m eval.run_eval --max 5", language="bash")

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div style="padding:2.8rem 0 1.8rem 0; max-width:780px;">
    <div style="display:flex; align-items:center; gap:14px; margin-bottom:10px;">
        <div style="
            width:44px; height:44px; border-radius:12px; flex-shrink:0;
            background:linear-gradient(135deg,#6366F1,#7C3AED);
            display:flex; align-items:center; justify-content:center;
            font-size:22px; box-shadow:0 4px 16px rgba(99,102,241,0.35);
        ">&#128300;</div>
        <h1 style="
            margin:0; font-size:2rem; line-height:1.1;
            font-family:'Playfair Display',Georgia,serif;
            background:linear-gradient(135deg,#E2E8F0 20%,#A5B4FC 60%,#C4B5FD 100%);
            -webkit-background-clip:text; -webkit-text-fill-color:transparent;
            background-clip:text;
        ">Multi-Agent Research System</h1>
    </div>
    <div style="display:flex; gap:8px; flex-wrap:wrap; padding-left:58px;">
        <span style="background:#111827;border:1px solid #1E2A3B;border-radius:999px;padding:3px 12px;font-size:0.75rem;color:#475569;">LangGraph</span>
        <span style="background:#111827;border:1px solid #1E2A3B;border-radius:999px;padding:3px 12px;font-size:0.75rem;color:#475569;">Groq &bull; Llama 4 Scout</span>
        <span style="background:#111827;border:1px solid #1E2A3B;border-radius:999px;padding:3px 12px;font-size:0.75rem;color:#475569;">DuckDuckGo</span>
        <span style="background:#111827;border:1px solid #1E2A3B;border-radius:999px;padding:3px 12px;font-size:0.75rem;color:#475569;">Zero paid API cost</span>
    </div>
</div>
""", unsafe_allow_html=True)

# ── Query input ───────────────────────────────────────────────────────────────
if "query_input" not in st.session_state:
    st.session_state["query_input"] = ""


def _set_example(text: str):
    """Callback: fill the query box from an example chip (runs before rerun)."""
    st.session_state["query_input"] = text


_, mid, _ = st.columns([0.05, 0.9, 0.05])
with mid:
    # Example chips (outside the form — regular buttons can't live in st.form)
    st.markdown("""
    <p style="color:#2D3A4A; font-size:0.72rem; font-weight:600; letter-spacing:0.1em;
              text-transform:uppercase; margin:0 0 8px 0;">Try an example</p>
    """, unsafe_allow_html=True)
    chip_cols = st.columns(4)
    examples = [
        "Business model of Zara",
        "State of quantum computing 2025",
        "How do LLMs work?",
        "GLP-1 drugs market impact",
    ]
    for col, example in zip(chip_cols, examples):
        col.button(example, key=f"chip_{example}", type="secondary",
                   on_click=_set_example, args=(example,), use_container_width=True)

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

    # Query form — pressing Enter in the text box submits it
    with st.form("research_form", clear_on_submit=False, border=False):
        query = st.text_input(
            "RESEARCH QUERY",
            placeholder="Ask anything — e.g. Compare the battery supply-chain strategies of Tesla, BYD, and Volkswagen",
            key="query_input",
        )
        opt_col, btn_col = st.columns([0.62, 0.38])
        with opt_col:
            compare_mode = st.toggle("Compare with single-agent baseline", value=False)
        with btn_col:
            run_btn = st.form_submit_button("Research", type="primary", use_container_width=True)

# ── Research run ──────────────────────────────────────────────────────────────
if run_btn and query.strip():

    if compare_mode:
        left, right = st.columns(2, gap="large")
    else:
        _, left, _ = st.columns([0.05, 0.9, 0.05])

    # ── Multi-agent ────────────────────────────────────────────────────────────
    with left:
        if compare_mode:
            st.markdown("""
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:1rem;">
                <div style="width:8px;height:8px;background:#6366F1;border-radius:50%;"></div>
                <span style="color:#94A3B8;font-size:0.82rem;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;">Multi-Agent System</span>
            </div>""", unsafe_allow_html=True)

        accumulated: dict = {"worker_results": []}
        start_ts = time.time()

        status_widget = st.status("Initialising research graph...", expanded=True)

        with status_widget:
            try:
                from graph.builder import research_graph

                for event in research_graph.stream(
                    {"query": query, "worker_results": []},
                    stream_mode="updates",
                ):
                    for node_name, update in event.items():
                        if not isinstance(update, dict):
                            continue

                        for k, v in update.items():
                            if k == "worker_results" and isinstance(v, list):
                                accumulated["worker_results"].extend(v)
                            else:
                                accumulated[k] = v

                        if node_name == "analyze":
                            plan = update.get("plan", [])
                            complexity = update.get("complexity", "")
                            st.markdown(f"""
                            <div style="background:#0D1117;border:1px solid #1E2A3B;border-radius:10px;padding:12px 16px;margin:4px 0;">
                                <div style="color:#6366F1;font-size:0.72rem;font-weight:700;letter-spacing:0.1em;text-transform:uppercase;margin-bottom:8px;">
                                    Plan &bull; {complexity} query &bull; {len(plan)} subtask(s)
                                </div>
                                {"".join(f'<div style="color:#64748B;font-size:0.82rem;padding:2px 0;">&#8227; {t["objective"][:85]}...</div>' for t in plan)}
                            </div>""", unsafe_allow_html=True)

                        elif node_name == "worker_node":
                            for wr in update.get("worker_results", []):
                                n = len(wr.get("findings", []))
                                st.markdown(f"""
                                <div style="display:flex;align-items:center;gap:8px;padding:3px 0;">
                                    <span style="color:#10B981;font-size:0.8rem;">&#10003;</span>
                                    <span style="color:#475569;font-size:0.82rem;">
                                        Worker {wr.get("task_id","?")} &mdash;
                                        <span style="color:#6366F1;font-weight:600;">{n} findings</span>
                                    </span>
                                </div>""", unsafe_allow_html=True)

                        elif node_name == "synthesize":
                            st.markdown("""
                            <div style="display:flex;align-items:center;gap:8px;padding:3px 0;">
                                <span style="color:#F59E0B;font-size:0.8rem;">&#8635;</span>
                                <span style="color:#475569;font-size:0.82rem;">Synthesising findings...</span>
                            </div>""", unsafe_allow_html=True)

                        elif node_name == "cite":
                            st.markdown("""
                            <div style="display:flex;align-items:center;gap:8px;padding:3px 0;">
                                <span style="color:#F59E0B;font-size:0.8rem;">&#8635;</span>
                                <span style="color:#475569;font-size:0.82rem;">Adding citations...</span>
                            </div>""", unsafe_allow_html=True)

                elapsed = time.time() - start_ts
                status_widget.update(
                    label=f"Complete in {elapsed:.1f}s", state="complete", expanded=False
                )

            except Exception as exc:
                status_widget.update(label="Error", state="error")
                st.error(f"Research failed: {exc}")
                st.stop()

        # ── Report ─────────────────────────────────────────────────────────────
        final_report = accumulated.get("cited_report") or accumulated.get("synthesis") or ""
        if final_report:
            from utils.export import export_to_word

            safe_title = re.sub(r'[^\w\s-]', '', query[:50]).strip().replace(' ', '_')
            report_title = f"Research: {query[:60]}"

            # Report header bar
            st.markdown(f"""
            <div style="
                display:flex; align-items:center; justify-content:space-between;
                padding:14px 0 10px 0; margin-top:1rem;
                border-top:1px solid #1E2A3B;
            ">
                <div>
                    <span style="color:#2D3A4A;font-size:0.72rem;font-weight:600;letter-spacing:0.1em;text-transform:uppercase;">Research Report</span>
                    <span style="color:#1E2A3B;margin:0 8px;">|</span>
                    <span style="color:#2D3A4A;font-size:0.75rem;">Completed in <strong style="color:#6366F1;">{elapsed:.1f}s</strong></span>
                </div>
            </div>
            """, unsafe_allow_html=True)

            # Export — Word download
            dl_col, _ = st.columns([0.22, 0.78])
            with dl_col:
                try:
                    word_bytes = export_to_word(report_title, final_report, query)
                    st.download_button(
                        "⬇  Download Word",
                        data=word_bytes,
                        file_name=f"{safe_title}.docx",
                        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        use_container_width=True,
                    )
                except Exception as e:
                    st.warning(f"Word export: {e}")

            # Report body wrapped in styled div
            st.markdown(
                f'<div class="report-body">{_md_to_html(final_report)}</div>',
                unsafe_allow_html=True,
            )

        else:
            st.warning("No report generated — check your API key and provider config.")

    # ── Single-agent comparison ────────────────────────────────────────────────
    if compare_mode:
        with right:
            st.markdown("""
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:1rem;">
                <div style="width:8px;height:8px;background:#F59E0B;border-radius:50%;"></div>
                <span style="color:#94A3B8;font-size:0.82rem;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;">Single-Agent Baseline</span>
            </div>""", unsafe_allow_html=True)

            with st.spinner("Running single agent (sequential)..."):
                try:
                    from baseline.single_agent import run_single_agent
                    single_result = run_single_agent(query)
                    single_report = single_result["report"]
                    single_latency = single_result["latency"]
                except Exception as exc:
                    st.error(f"Single-agent failed: {exc}")
                    single_report = ""
                    single_latency = 0.0

            if single_report:
                st.markdown(f"""
                <div style="padding:14px 0 10px 0;border-top:1px solid #1E2A3B;margin-top:1rem;">
                    <span style="color:#2D3A4A;font-size:0.72rem;font-weight:600;letter-spacing:0.1em;text-transform:uppercase;">Report</span>
                    <span style="color:#1E2A3B;margin:0 8px;">|</span>
                    <span style="color:#2D3A4A;font-size:0.75rem;">Completed in <strong style="color:#F59E0B;">{single_latency:.1f}s</strong></span>
                </div>""", unsafe_allow_html=True)

                st.markdown(
                    f'<div class="report-body">{_md_to_html(single_report)}</div>',
                    unsafe_allow_html=True,
                )

            # Comparison metrics
            if final_report and single_report:
                st.markdown("<div style='height:1.5rem'></div>", unsafe_allow_html=True)
                m1, m2 = st.columns(2)
                with m1:
                    st.metric("Multi-agent", f"{elapsed:.1f}s")
                with m2:
                    delta = single_latency - elapsed
                    st.metric("Single-agent", f"{single_latency:.1f}s",
                              delta=f"{delta:+.1f}s", delta_color="inverse")
                st.caption("Run `python -m eval.run_eval` for full quality scoring across 20 questions.")


