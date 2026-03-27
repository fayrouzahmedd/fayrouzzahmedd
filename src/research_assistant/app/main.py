from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import settings
from app.rag_service import RAGService
from app.schemas import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
    QueryRequest,
    QueryResponse,
    UploadResponse,
)

app = FastAPI(
    title="Research Paper RAG API",
    version="2.0.0",
    description="FastAPI backend for uploaded-paper RAG chat and PowerPoint generation.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

rag_service = RAGService()


@app.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(status="ok")


@app.post("/api/v1/papers/upload", response_model=UploadResponse)
def upload_paper(file: UploadFile = File(...)) -> UploadResponse:
    try:
        return rag_service.upload_pdf(file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Upload failed: {exc}") from exc


@app.post("/api/v1/chat", response_model=ChatResponse)
def chat_with_uploaded_paper(request: ChatRequest) -> ChatResponse:
    try:
        return rag_service.answer_uploaded_paper(
            paper_id=request.paper_id,
            user_query=request.query,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Chat failed: {exc}") from exc


@app.get("/api/v1/presentations/{filename}")
def download_presentation(filename: str):
    file_path = settings.presentations_dir / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Presentation not found.")
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
    )


# keep old arXiv endpoint if you want backward compatibility
@app.post("/api/v1/rag/query", response_model=QueryResponse)
def query_paper(request: QueryRequest) -> QueryResponse:
    try:
        return rag_service.answer_query(request.query)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Internal server error: {exc}") from exc