# Research Assistant RAG

A full-stack research assistant that lets users upload a research paper PDF, chat with grounded answers based on the uploaded paper, and generate a PowerPoint presentation from the paper on request.

## Features

- FastAPI backend
- React frontend with Vite
- Upload a PDF research paper
- Extract paper text from PDF
- Chunking and embeddings with FAISS
- Grounded question answering with retrieved source chunks
- Generate a PowerPoint presentation from the uploaded paper
- Optional arXiv retrieval flow kept for backward compatibility
- Dockerized frontend and backend
- Local development with VS Code

## Main User Flow

1. Upload a PDF paper from the UI
2. Backend saves the file and extracts text
3. Backend chunks the text and builds a FAISS vector store
4. User asks questions in the chat interface
5. Backend retrieves relevant chunks and answers using only the uploaded paper
6. If the user asks for a presentation or PowerPoint, the backend generates a `.pptx` file and returns a download link

## Tech Stack

### Backend
- FastAPI
- LangChain
- OpenAI
- FAISS
- PyPDF
- python-pptx

### Frontend
- React
- Vite
- Axios

## Project Structure

```text
research_assistant/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── schemas.py
│   ├── rag_service.py
│   ├── ppt_service.py
│   └── __init__.py
├── data/
│   ├── papers/
│   ├── vectorstores/
│   ├── metadata/
│   └── presentations/
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── main.jsx
│   │   └── index.css
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── vite.config.js
│   └── package.json
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .dockerignore
├── .gitignore
└── .env

## To run project 
- docker compose up --build

## To stop everything 
- docker compose down 

## Create a .env file in the project root 
```
OPENAI_API_KEY=your_openai_api_key_here
MODEL_NAME=gpt-4o-mini
EMBEDDING_MODEL=text-embedding-3-small
DATA_DIR=./data
TOP_K=4
CHUNK_SIZE=1200
CHUNK_OVERLAP=200
```