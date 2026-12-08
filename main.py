import hashlib

import pandas as pd
import streamlit as st
from groq import APIError

from config import GROQ_API_KEY, MODELS, DEFAULT_MODEL
from core.loader import load_file
from core.analyzer import stream_response, MODES
from utils.formatter import build_context
from utils.profiler import profile, DataProfile
from utils.visualizer import (
    numeric_distributions,
    correlation_heatmap,
    missing_values_chart,
    top_categories,
)

SUGGESTED_PROMPTS = [
    "Summarize this dataset and highlight key insights",
    "Identify data quality issues and suggest fixes",
    "What are the strongest correlations in this data?",
    "Identify outliers and anomalies",
    "Generate Python code for exploratory data analysis",
]

st.set_page_config(page_title="Groq Data Analyzer", page_icon="📊", layout="wide")

st.markdown(
    """
    <style>
    .block-container { max-width: 1440px; padding-top: 2rem; padding-bottom: 3rem; }
    [data-testid="stSidebar"] { border-right: 1px solid rgba(120, 130, 150, .18); }
    .app-hero {
        padding: 1.5rem 1.75rem;
        margin-bottom: 1.5rem;
        border: 1px solid rgba(120, 130, 150, .22);
        border-radius: 18px;
        background: linear-gradient(120deg, rgba(43, 108, 176, .12), rgba(90, 103, 216, .06));
    }
    .app-hero h1 { margin: 0 0 .35rem; font-size: 2rem; }
    .app-hero p { margin: 0; color: #718096; }
    </style>
    """,
    unsafe_allow_html=True,
)

if not GROQ_API_KEY:
    st.error("Groq API key not found. Add GROQ_API_KEY to your .env file or Streamlit secrets.")
    st.code("GROQ_API_KEY=your_groq_api_key_here", language="text")
    st.stop()

for key, default in (
    ("messages", []),
    ("pending_prompt", None),
):
    if key not in st.session_state:
        st.session_state[key] = default


def _clear_dataset() -> None:
    for key in ("df", "context", "data_profile", "filename", "dataset_fingerprint"):
        st.session_state.pop(key, None)


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("📊 Data Analyzer")
    st.caption("Explore your data with AI")

    uploaded = st.file_uploader(
        "Upload a dataset",
        type=["csv", "xlsx", "xls", "json"],
        help="CSV, Excel, or JSON files",
    )
    if uploaded:
        fingerprint = hashlib.sha256(
            uploaded.name.encode("utf-8") + b"\0" + uploaded.getvalue()
        ).hexdigest()
        if fingerprint != st.session_state.get("dataset_fingerprint"):
            try:
                with st.spinner("Loading and profiling dataset..."):
                    df = load_file(uploaded)
                    data_profile = profile(df)
                    context = build_context(df)
            except (ValueError, UnicodeDecodeError, OSError, ImportError) as exc:
                _clear_dataset()
                st.error(f"Could not load {uploaded.name}: {exc}")
            else:
                st.session_state.update(
                    {
                        "df": df,
                        "context": context,
                        "data_profile": data_profile,
                        "messages": [],
                        "filename": uploaded.name,
                        "dataset_fingerprint": fingerprint,
                    }
                )
                st.success(f"{df.shape[0]:,} rows × {df.shape[1]} columns loaded.")
    elif st.session_state.get("dataset_fingerprint"):
        _clear_dataset()

    st.divider()

    model_names = list(MODELS)
    default_model = next(
        (name for name, model in MODELS.items() if model == DEFAULT_MODEL),
        model_names[0],
    )
    selected_model = st.selectbox(
        "Model",
        model_names,
        index=model_names.index(default_model),
    )
    selected_mode = st.selectbox(
        "Mode",
        list(MODES.keys()),
        help="Choose insights, Python code, or data quality recommendations.",
    )
    st.caption(
        "Dataset summaries and sampled rows are sent to Groq when you ask a "
        "question. Avoid uploading sensitive data."
    )
    st.divider()

    if st.session_state.get("messages"):
        if st.button("Clear Chat", use_container_width=True):
            st.session_state["messages"] = []
            st.rerun()

        chat_export = "\n\n".join(
            f"{'You' if m['role'] == 'user' else 'AI'}: {m['content']}"
            for m in st.session_state["messages"]
        )
        st.download_button(
            "Export Chat",
            data=chat_export,
            file_name="chat_export.txt",
            mime="text/plain",
            use_container_width=True,
        )

# ── Session init ──────────────────────────────────────────────────────────────
if "df" not in st.session_state:
    st.markdown(
        """
        <div class="app-hero">
            <h1>Groq Data Analyzer</h1>
            <p>Turn raw data into clear insights, visualizations, and practical next steps.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.info("Upload a CSV, Excel, or JSON dataset from the sidebar to get started.")
    st.stop()

df: pd.DataFrame = st.session_state["df"]
data_profile: DataProfile = st.session_state["data_profile"]

def _safe_display(frame: pd.DataFrame) -> pd.DataFrame:
    obj_cols = frame.select_dtypes(include=["object", "str"]).columns
    safe_frame = frame.copy()
    for column in obj_cols:
        safe_frame[column] = safe_frame[column].astype("string")
    return safe_frame


# ── Tabs ──────────────────────────────────────────────────────────────────────
st.markdown(
    f"""
    <div class="app-hero">
        <h1>Groq Data Analyzer</h1>
        <p>Currently exploring <strong>{st.session_state.get('filename', 'your dataset')}</strong>.
        Ask a question, inspect visual patterns, or review column quality.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
tab_chat, tab_viz, tab_profile = st.tabs(["💬 Chat", "📈 Visualize", "🔍 Profile"])

# ── Chat Tab ──────────────────────────────────────────────────────────────────
with tab_chat:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Rows", f"{df.shape[0]:,}")
    c2.metric("Columns", df.shape[1])
    c3.metric("Missing", int(df.isnull().sum().sum()))
    c4.metric("Duplicates", data_profile.duplicate_rows)

    with st.expander("Data preview", expanded=False):
        st.dataframe(_safe_display(df.head(10)), use_container_width=True)

    with st.expander("Suggested questions"):
        prompt_columns = st.columns(2)
        for i, text in enumerate(SUGGESTED_PROMPTS):
            if prompt_columns[i % 2].button(
                text,
                key=f"sp_{i}",
                use_container_width=True,
            ):
                st.session_state["pending_prompt"] = text

    st.divider()

    for msg in st.session_state["messages"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    user_input = st.chat_input("Ask a question about your data...")
    prompt = st.session_state.pop("pending_prompt", None) or user_input

    if prompt:
        st.session_state["messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            try:
                response = st.write_stream(
                    stream_response(
                        data_context=st.session_state["context"],
                        messages=st.session_state["messages"],
                        model=MODELS[selected_model],
                        mode=selected_mode,
                    )
                )
            except APIError as exc:
                st.error(f"Groq request failed: {exc}")
            else:
                st.session_state["messages"].append(
                    {"role": "assistant", "content": response}
                )

# ── Visualize Tab ─────────────────────────────────────────────────────────────
with tab_viz:
    if not data_profile.numeric_cols and not data_profile.categorical_cols:
        st.info("No plottable columns found in this dataset.")
    else:
        if data_profile.numeric_cols:
            st.plotly_chart(
                numeric_distributions(df, data_profile.numeric_cols),
                use_container_width=True,
            )

        if len(data_profile.numeric_cols) >= 2:
            st.plotly_chart(
                correlation_heatmap(df, data_profile.numeric_cols),
                use_container_width=True,
            )

    missing_fig = missing_values_chart(df)
    if missing_fig:
        st.plotly_chart(missing_fig, use_container_width=True)
    else:
        st.success("No missing values found.")

    if data_profile.categorical_cols:
        st.subheader("Category Distribution")
        selected_cat = st.selectbox(
            "Select column",
            data_profile.categorical_cols,
        )
        st.plotly_chart(
            top_categories(df, selected_cat),
            use_container_width=True,
        )

# ── Profile Tab ───────────────────────────────────────────────────────────────
with tab_profile:
    st.subheader(
        f"Column Profiles — {st.session_state.get('filename', 'dataset')}"
    )

    profile_rows = [
        {
            "Column": col.name,
            "Type": col.dtype,
            "Null %": f"{col.null_pct}%",
            "Unique": col.unique_count,
            "Samples": ", ".join(str(v) for v in col.sample_values),
        }
        for col in data_profile.columns
    ]

    st.dataframe(
        pd.DataFrame(profile_rows),
        use_container_width=True,
        hide_index=True,
    )
