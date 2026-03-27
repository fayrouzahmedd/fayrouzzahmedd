import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import arxiv
import requests
from fastapi import UploadFile
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from pypdf import PdfReader

from app.config import settings
from app.ppt_service import PPTService
from app.schemas import ChatResponse, QueryResponse, SourceChunk, UploadResponse


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


@dataclass
class StoredPaper:
    paper_id: str
    title: str
    pdf_path: Path
    vectorstore_path: Path
    metadata_path: Path


@dataclass
class ArxivPaper:
    paper_id: str
    title: str
    summary: str
    pdf_url: str
    local_pdf_path: Path


class RAGService:
    def __init__(self) -> None:
        ensure_dir(settings.papers_dir)
        ensure_dir(settings.vectorstores_dir)
        ensure_dir(settings.metadata_dir)
        ensure_dir(settings.presentations_dir)

        self.embeddings = OpenAIEmbeddings(
            model=settings.embedding_model,
            api_key=settings.openai_api_key,
        )
        self.llm = ChatOpenAI(
            model=settings.model_name,
            api_key=settings.openai_api_key,
            temperature=0,
        )
        self.ppt_service = PPTService()
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    def _metadata_file(self, paper_id: str) -> Path:
        return settings.metadata_dir / f"{paper_id}.json"

    def _vectorstore_dir(self, paper_id: str) -> Path:
        return settings.vectorstores_dir / paper_id

    def _paper_file(self, paper_id: str, filename: str) -> Path:
        return settings.papers_dir / f"{paper_id}_{filename}"

    def _safe_name(self, filename: str) -> str:
        return re.sub(r"[^a-zA-Z0-9._-]+", "_", filename)

    def _save_metadata(self, data: dict) -> None:
        self._metadata_file(data["paper_id"]).write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _load_metadata(self, paper_id: str) -> dict:
        path = self._metadata_file(paper_id)
        if not path.exists():
            raise ValueError("Paper not found. Please upload the PDF again.")
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def extract_text_from_pdf(pdf_path: Path) -> str:
        reader = PdfReader(str(pdf_path))
        pages: list[str] = []

        for page in reader.pages:
            text = page.extract_text() or ""
            if text.strip():
                pages.append(text)

        full_text = "\n\n".join(pages).strip()
        if not full_text:
            raise ValueError(f"No extractable text found in PDF: {pdf_path}")
        return full_text

    def infer_title_from_text(self, text: str, fallback: str) -> str:
        for line in text.splitlines()[:20]:
            cleaned = line.strip()
            if len(cleaned) > 20 and len(cleaned) < 250:
                return cleaned
        return fallback

    def create_documents(self, text: str, metadata: dict) -> list[Document]:
        chunks = self.text_splitter.split_text(text)
        return [
            Document(
                page_content=chunk,
                metadata={**metadata, "chunk_index": idx},
            )
            for idx, chunk in enumerate(chunks)
        ]

    def build_or_load_vectorstore(self, paper_id: str, text: str, metadata: dict) -> tuple[FAISS, int]:
        vectorstore_path = self._vectorstore_dir(paper_id)

        if vectorstore_path.exists():
            store = FAISS.load_local(
                str(vectorstore_path),
                self.embeddings,
                allow_dangerous_deserialization=True,
            )
            return store, -1

        docs = self.create_documents(text, metadata)
        vectorstore = FAISS.from_documents(docs, self.embeddings)
        ensure_dir(vectorstore_path)
        vectorstore.save_local(str(vectorstore_path))
        return vectorstore, len(docs)

    def upload_pdf(self, file: UploadFile) -> UploadResponse:
        if not file.filename or not file.filename.lower().endswith(".pdf"):
            raise ValueError("Only PDF files are supported.")

        paper_id = str(uuid.uuid4())
        safe_filename = self._safe_name(file.filename)
        pdf_path = self._paper_file(paper_id, safe_filename)

        content = file.file.read()
        pdf_path.write_bytes(content)

        text = self.extract_text_from_pdf(pdf_path)
        title = self.infer_title_from_text(text, Path(file.filename).stem)

        metadata = {
            "paper_id": paper_id,
            "paper_title": title,
            "pdf_path": str(pdf_path),
            "original_filename": file.filename,
        }

        _, chunks_count = self.build_or_load_vectorstore(
            paper_id=paper_id,
            text=text,
            metadata=metadata,
        )

        self._save_metadata(metadata)

        return UploadResponse(
            paper_id=paper_id,
            paper_title=title,
            filename=file.filename,
            chunks_count=max(chunks_count, 0),
            message="PDF uploaded and indexed successfully.",
        )

    @staticmethod
    def format_context(retrieved_docs: list[Document]) -> str:
        return "\n\n".join(
            f"[Chunk {idx} | metadata={doc.metadata}]\n{doc.page_content}"
            for idx, doc in enumerate(retrieved_docs, start=1)
        )

    def _presentation_requested(self, query: str) -> bool:
        q = query.lower()
        triggers = [
            "generate powerpoint",
            "generate a powerpoint",
            "create powerpoint",
            "make powerpoint",
            "make a presentation",
            "create a presentation",
            "generate presentation",
            "ppt",
            "pptx",
            "slides",
            "powerpoint presentation",
        ]
        return any(trigger in q for trigger in triggers)

    def answer_uploaded_paper(self, paper_id: str, user_query: str) -> ChatResponse:
        metadata = self._load_metadata(paper_id)
        pdf_path = Path(metadata["pdf_path"])
        title = metadata["paper_title"]

        text = self.extract_text_from_pdf(pdf_path)
        vectorstore, _ = self.build_or_load_vectorstore(
            paper_id=paper_id,
            text=text,
            metadata=metadata,
        )

        if self._presentation_requested(user_query):
            filename = self.ppt_service.create_presentation(
                paper_id=paper_id,
                paper_title=title,
                paper_text=text,
            )
            return ChatResponse(
                paper_id=paper_id,
                paper_title=title,
                answer="The PowerPoint presentation has been generated successfully.",
                action="presentation",
                presentation_filename=filename,
                presentation_url=f"/api/v1/presentations/{filename}",
                sources=[],
            )

        retrieved_docs = vectorstore.similarity_search(user_query, k=settings.top_k)
        context = self.format_context(retrieved_docs)

        prompt = f"""
You are a research assistant answering questions about one uploaded scientific paper.

Rules:
- Use only the provided context from the uploaded paper.
- Do not invent facts.
- If the answer is not supported by the context, say you could not find enough evidence in the paper.
- Answer clearly and naturally.
- Mention the paper title when helpful.

Paper title: {title}
User question: {user_query}

Context:
{context}
"""
        response = self.llm.invoke(prompt)
        answer = response.content if isinstance(response.content, str) else str(response.content)

        return ChatResponse(
            paper_id=paper_id,
            paper_title=title,
            answer=answer,
            action="answer",
            sources=[
                SourceChunk(content=doc.page_content, metadata=doc.metadata)
                for doc in retrieved_docs
            ],
        )

    # Keep original arXiv flow if you still want it
    def _extract_explicit_paper_title(self, user_query: str) -> Optional[str]:
        query = user_query.strip()
        patterns = [
            r'in\s+"([^"]+)"',
            r"in\s+'([^']+)'",
            r'according to\s+"([^"]+)"',
            r"according to\s+'([^']+)'",
            r'paper\s+"([^"]+)"',
            r"paper\s+'([^']+)'",
            r'called\s+"([^"]+)"',
            r"called\s+'([^']+)'",
            r'titled\s+"([^"]+)"',
            r"titled\s+'([^']+)'",
            r'in\s+([A-Z][A-Za-z0-9,:()\-/\s]+?)\s+paper\b',
        ]
        for pattern in patterns:
            match = re.search(pattern, query, flags=re.IGNORECASE)
            if match:
                candidate = match.group(1).strip(" .,:;!?")
                if len(candidate) >= 5:
                    return candidate

        known_tail_match = re.search(r"in\s+(.+?)\s+paper$", query, flags=re.IGNORECASE)
        if known_tail_match:
            candidate = known_tail_match.group(1).strip(" .,:;!?")
            if len(candidate) >= 5:
                return candidate
        return None

    @staticmethod
    def _build_arxiv_paper(result: arxiv.Result, pdf_path: Path) -> ArxivPaper:
        pdf_url = result.pdf_url
        if pdf_url and not pdf_url.endswith(".pdf"):
            pdf_url = pdf_url.replace("/abs/", "/pdf/") + ".pdf"

        return ArxivPaper(
            paper_id=result.get_short_id(),
            title=result.title,
            summary=result.summary,
            pdf_url=pdf_url,
            local_pdf_path=pdf_path,
        )

    def _download_pdf(self, paper: ArxivPaper) -> None:
        if paper.local_pdf_path.exists():
            return

        response = requests.get(paper.pdf_url, timeout=30)
        if response.status_code != 200:
            raise ValueError(
                f"Failed to download PDF for paper '{paper.title}'. "
                f"Status code: {response.status_code}"
            )

        with open(paper.local_pdf_path, "wb") as pdf_file:
            pdf_file.write(response.content)

    def _search_arxiv_once(self, query: str, max_results: int = 5) -> list[arxiv.Result]:
        client = arxiv.Client()
        search = arxiv.Search(
            query=query,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.Relevance,
        )
        return list(client.results(search))

    def search_and_download_paper(self, user_query: str) -> ArxivPaper:
        explicit_title = self._extract_explicit_paper_title(user_query)
        search_queries: list[str] = []

        if explicit_title:
            search_queries.extend([
                f'ti:"{explicit_title}"',
                explicit_title,
                user_query,
            ])
        else:
            search_queries.extend([
                user_query,
                f"all:{user_query}",
            ])

        last_error: Optional[Exception] = None
        results: list[arxiv.Result] = []

        for query in search_queries:
            try:
                results = self._search_arxiv_once(query=query, max_results=5)
                if results:
                    break
            except Exception as exc:
                last_error = exc

        if not results:
            if last_error is not None:
                raise ValueError(f"arXiv search failed: {last_error}")
            raise ValueError("No relevant paper found on arXiv for this query.")

        result = results[0]
        safe_id = result.get_short_id().replace("/", "_")
        pdf_path = settings.papers_dir / f"{safe_id}.pdf"
        paper = self._build_arxiv_paper(result=result, pdf_path=pdf_path)
        self._download_pdf(paper)
        return paper

    def answer_query(self, user_query: str) -> QueryResponse:
        paper = self.search_and_download_paper(user_query=user_query)
        text = self.extract_text_from_pdf(paper.local_pdf_path)
        metadata = {
            "paper_id": paper.paper_id,
            "paper_title": paper.title,
            "pdf_path": str(paper.local_pdf_path),
        }
        vectorstore, _ = self.build_or_load_vectorstore(
            paper_id=paper.paper_id,
            text=text,
            metadata=metadata,
        )
        retrieved_docs = vectorstore.similarity_search(user_query, k=settings.top_k)
        context = self.format_context(retrieved_docs)

        prompt = f"""
You are a research assistant answering questions about one scientific paper.

Rules:
- Use only the provided context from the retrieved paper.
- Do not invent facts.
- If the answer is not supported by the context, say you could not find enough evidence in the paper.
- Answer in natural language.
- Be concise and technically accurate.

Retrieved paper:
Title: {paper.title}
arXiv ID: {paper.paper_id}

User question: {user_query}

Context:
{context}
"""
        response = self.llm.invoke(prompt)
        answer = response.content if isinstance(response.content, str) else str(response.content)

        return QueryResponse(
            paper_title=paper.title,
            paper_id=paper.paper_id,
            answer=answer,
            sources=[SourceChunk(content=doc.page_content, metadata=doc.metadata) for doc in retrieved_docs],
        )