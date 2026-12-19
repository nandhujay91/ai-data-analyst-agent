# AI Data Analyst Agent

An AI-powered data analyst that allows users to ask questions about business data in natural language and receive answers based on SQL queries.

## Project Overview

This project demonstrates how Large Language Models (LLMs) can help users analyse structured e-commerce data without writing SQL manually.

Users can ask questions in plain English. The AI agent generates SQL queries, executes them against a SQLite database, and presents the results in natural language.

The application uses **Ollama with Qwen 2.5**, allowing the language model to run locally without relying on a paid external LLM API.

## How It Works

1. The user asks a question in natural language.
2. The AI agent understands the request and generates an SQL query.
3. The SQL tool executes the query against the SQLite database.
4. The query results are returned to the agent.
5. The agent presents the results in a readable response.

## Architecture

```text
User Question
      |
      v
AI Data Analyst Agent
   (Ollama - Qwen 2.5)
      |
      v
SQL Query Generation
      |
      v
SQL Execution Tool
      |
      v
SQLite Database
  (7 Related Tables)
      |
      v
Query Results
      |
      v
Natural Language Answer
```

The application uses a **single-agent architecture with one SQL execution tool**.

## Project Screenshots

### 1. Customer Analysis by Region

The agent converts a natural-language question into SQL, retrieves customer counts by region, and presents the results.

![Customer Analysis by Region](screenshots/agent-demo.png)

### 2. Top 10 Customers by Spending

The agent performs customer and order analysis using JOINs, filtering, aggregation and sorting.

![Top 10 Customers by Spending](screenshots/customer-spending-analysis.png)

## Key Features

- Natural language to SQL query generation.
- Local LLM integration using Ollama and Qwen 2.5.
- SQL execution against a relational SQLite database.
- Support for filtering, grouping, sorting, aggregation and multi-table JOINs.
- Read-only SQL execution to prevent database modifications.
- SQL error handling and query correction.
- Validation of AI-generated answers against SQL results.
- Fallback to actual query results when the generated answer does not match the data.

## Dataset

The project uses the [FreeEcommerceTwin14M dataset](https://huggingface.co/datasets/HariJha/FreeEcommerceTwin14M) from Hugging Face.

It contains approximately **14.3 million records across seven related tables**.

| Table | Records |
|---|---:|
| Customers | 1,000,000 |
| Products | 50,000 |
| Sessions | 7,455,296 |
| Orders | 1,075,683 |
| Order Items | 4,280,732 |
| Returns | 400,293 |
| Support Tickets | 66,938 |
| **Total** | **14,328,942** |

The dataset is loaded into SQLite for analytical queries.

Dataset files and the local database are excluded from this repository.

## Technology Stack

| Area | Technologies |
|---|---|
| Programming | Python 3.11 |
| LLM | Ollama, Qwen 2.5 |
| Database | SQLite |
| AI Integration | Ollama Python Library, Tool Calling |
| Data Processing | Pandas, PyArrow |
| Environment Management | uv |
| Version Control | Git, GitHub |

## Example Business Questions

- How many customers are there in each region?
- What is the total revenue from delivered and shipped orders?
- Which products have the highest sales quantity?
- Who are the top 10 customers by spending?
- Which payment methods generate the most revenue?
- What are the most common customer support ticket categories?
- How long does it take to resolve support tickets?

## Project Structure

```text
ai-data-analyst-agent/
│
├── screenshots/
│   ├── agent-demo.png
│   └── customer-spending-analysis.png
│
├── agent.py
├── tools.py
├── setup_db.py
├── download_dataset.py
├── create_indexes.py
│
├── inspect_database.py
├── inspect_dataset.py
├── inspect_schema.py
├── list_dataset_files.py
├── validate_relationships.py
├── verify_dataset.py
│
├── style.py
├── test_ollama.py
│
├── data/                 # Local dataset files
├── database/             # Local SQLite database
│
├── pyproject.toml
├── uv.lock
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.11
- [uv](https://docs.astral.sh/uv/)
- [Ollama](https://ollama.com/)

### 1. Clone the repository

```bash
git clone https://github.com/nandhujay91/ai-data-analyst-agent.git

cd ai-data-analyst-agent
```

### 2. Install dependencies

```bash
uv sync
```

### 3. Install the local LLM

```bash
ollama pull qwen2.5:3b
```

Make sure Ollama is running before starting the application.

### 4. Download the dataset

```bash
uv run python download_dataset.py
```

### 5. Create the SQLite database

```bash
uv run python setup_db.py
```

### 6. Create database indexes

```bash
uv run python create_indexes.py
```

### 7. Run the application

```bash
uv run python agent.py
```

## Current Project Status

The core AI agent, local LLM integration, dataset ingestion, SQLite database, SQL execution tool and analytical query validation have been implemented and tested.

Further development is planned for API integration, automated testing, monitoring and deployment.

## Author

**Nandini Arjunan**

Data Engineering | AI Engineering | Python | SQL | LLM Applications

