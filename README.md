# InsightHub

A professional business knowledge and data web application built with FastAPI and a custom HTML, CSS, and JavaScript interface. Ask grounded questions about company documents, analyze CSV/Excel/JSON data, inspect charts and data quality, all in one workspace.

## Feature demo

![InsightHub feature walkthrough](docs/insighthub-demo.gif)

*15-second silent walkthrough using fictional sample data and demo AI responses. Configure a Groq API key to use live AI generation.*

---

## Features

- **Natural Language Analysis** — Ask questions about your data in plain English; responses stream in real time
- **3 AI Modes** — Switch between Analyst (insights), Code Gen (Python code), and Cleaner (data quality fixes)
- **3 Groq Models** — GPT-OSS 120B, GPT-OSS 20B, and Qwen 3.6 27B
- **Business data visuals** — Custom SVG trend lines, category distributions, missing-value summaries, and table previews
- **Readable AI responses** — Renders Markdown headings, lists, tables, and code in both chat workspaces
- **Briefing Studio** — Generate evidence-grounded reports from selected indexed documents and/or the active dataset; review charts and citations, then export Markdown or print to PDF
- **Column Profiler** — Per-column breakdown of data types, null rates, unique counts, and sample values
- **Quick Prompts** — One-click suggested analyses
- **Business document search (RAG)** — Index PDF, DOCX, Markdown, and text files, then ask questions answered from retrieved passages with file/page citations
- **Local NLP retrieval** — A TF-IDF sparse-vector index ranks relevant passages locally and persists them in SQLite
- **Custom responsive UI** — FastAPI serves a responsive frontend without Streamlit
- **Evidence-flow dashboard** — A visual map shows how trusted documents and business data become grounded answers and practical insights

---

## Project Structure

```
ai-data-analyzer/
├── main.py                 # FastAPI app and JSON API
├── config.py               # API key and model configuration
├── requirements.txt
├── web/
│   ├── index.html          # Application interface
│   ├── styles.css          # Responsive professional styling
│   └── app.js              # Browser-side API and UI behavior
├── core/
│   ├── loader.py           # CSV, Excel, and JSON ingestion
│   ├── analyzer.py         # Groq API calls and analysis modes
│   └── knowledge.py        # Document extraction, TF-IDF retrieval, and RAG
├── utils/
│   ├── formatter.py        # Dataset context for AI prompts
│   ├── profiler.py         # Column and dataset profiling
│   └── visualizer.py       # Plotly chart generation
└── tests/
    ├── test_api.py
    ├── test_loader.py
    └── test_knowledge.py
```

---

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/Madaxohower/ai-data-analyzer.git
cd ai-data-analyzer
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv
```

Activate it in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Or on macOS/Linux:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure your API key

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

On macOS/Linux:

```bash
cp .env.example .env
```

Add your [Groq API key](https://console.groq.com/keys) to `.env`:

```text
GROQ_API_KEY=your_groq_api_key_here
```

`AI_API_KEY` is also accepted for compatibility, but `GROQ_API_KEY` is recommended. Never commit your `.env` file or share your API key.

### 5. Run the web application

```powershell
python -m uvicorn main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser. The FastAPI JSON endpoints are documented at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

---

## Usage

1. Open **Data workspace** and upload a CSV, Excel, or JSON file for analysis.
2. Open **Knowledge base**, upload PDF, DOCX, Markdown, or text documents, then select **Index documents**.
3. Ask a question in the Knowledge chat; answers cite the source filename and page.
4. Use the data analyst chat, visual summaries, and column profile for dataset insights.
5. In **Briefing studio**, choose available sources, describe the decision or question, review the generated report, and download Markdown or print/save it as PDF.

Briefings are generated on demand and are not saved in server history. Export a copy when you want to keep one.

Example company use: index HR policies and operating procedures, then ask policy questions with citations; upload a sales export to inspect trends and data-quality issues.

> **Data privacy:** Document text and the search index remain in the local `knowledge_store` directory. Retrieved passages and chat history, dataset context in Data chat, and selected document/dataset evidence in Briefing studio are sent to Groq for generation. Do not upload confidential or personal data. This single-user portfolio app does not provide authentication or tenant isolation.

The SQLite search index persists locally in `knowledge_store/`. This lightweight TF-IDF retriever is designed for a portfolio/demo workspace; larger company deployments should use a managed vector database, access controls, and tenant isolation.

### Example Prompts

```
Summarize this dataset and highlight key insights
Identify data quality issues and suggest fixes
What are the strongest correlations in this data?
Identify outliers and anomalies
Generate Python code for exploratory data analysis
```

---

## Run the Tests

From the project directory, run:

```bash
python -m unittest discover -s tests
```

---

## Deployment

Run behind a production ASGI server or reverse proxy and configure `GROQ_API_KEY` through the host's secret manager. The included app is designed as a local, single-user portfolio project; add authentication, HTTPS, tenant isolation, and persistent database management before exposing it to a company or the public internet.

---

## Tech Stack

| Tool | Purpose |
|---|---|
| [FastAPI](https://fastapi.tiangolo.com/) | JSON API and static web server |
| HTML, CSS, JavaScript | Responsive browser interface |
| [Groq](https://groq.com) | LLM inference API |
| [Pandas](https://pandas.pydata.org) | Data loading and processing |
| [Python-dotenv](https://pypi.org/project/python-dotenv/) | Local environment variables |
| [SQLite](https://www.sqlite.org/) | Persistent local search index |
| [pypdf](https://pypdf.readthedocs.io/) | PDF text extraction |
| [python-docx](https://python-docx.readthedocs.io/) | Word document extraction |

---

## License

MIT
