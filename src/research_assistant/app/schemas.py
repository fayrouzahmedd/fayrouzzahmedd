from pydantic import BaseModel, Field


class SourceChunk(BaseModel):
    content: str
    metadata: dict


class HealthResponse(BaseModel):
    status: str


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=3, description="User question about a research paper")


class QueryResponse(BaseModel):
    paper_title: str
    paper_id: str
    answer: str
    sources: list[SourceChunk]


class UploadResponse(BaseModel):
    paper_id: str
    paper_title: str
    filename: str
    chunks_count: int
    message: str


class ChatRequest(BaseModel):
    paper_id: str
    query: str = Field(..., min_length=2)


class ChatResponse(BaseModel):
    paper_id: str
    paper_title: str
    answer: str
    sources: list[SourceChunk] = []
    action: str = "answer"
    presentation_url: str | None = None
    presentation_filename: str | None = None