import json
import re
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches, Pt

from langchain_openai import ChatOpenAI

from app.config import settings


class PPTService:
    def __init__(self) -> None:
        self.llm = ChatOpenAI(
            model=settings.model_name,
            api_key=settings.openai_api_key,
            temperature=0.2,
        )

    def _safe_filename(self, name: str) -> str:
        cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_")
        return cleaned or "paper_presentation"

    def build_slide_plan(self, paper_title: str, paper_text: str) -> dict:
        excerpt = paper_text[:20000]

        prompt = f"""
You are helping generate a concise academic PowerPoint presentation.

Return valid JSON only in this exact format:
{{
  "title": "string",
  "subtitle": "string",
  "slides": [
    {{
      "title": "string",
      "bullets": ["string", "string", "string"]
    }}
  ]
}}

Rules:
- Create 6 to 8 slides total.
- Include slides for: problem, methodology, dataset/experimental setup if available, results, limitations, conclusion.
- Keep each bullet short and presentation-friendly.
- Use only the paper content below.
- Do not include markdown fences.

Paper title: {paper_title}

Paper content:
{excerpt}
"""
        response = self.llm.invoke(prompt)
        raw = response.content if isinstance(response.content, str) else str(response.content)

        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {
                "title": paper_title,
                "subtitle": "Auto-generated research summary",
                "slides": [
                    {
                        "title": "Overview",
                        "bullets": [
                            "This presentation was generated from the uploaded research paper.",
                            "The system extracted the paper text and summarized it automatically.",
                            "Review the content before using it in a formal demo."
                        ],
                    }
                ],
            }

    def create_presentation(self, paper_id: str, paper_title: str, paper_text: str) -> str:
        plan = self.build_slide_plan(paper_title, paper_text)

        prs = Presentation()

        # Title slide
        slide = prs.slides.add_slide(prs.slide_layouts[0])
        slide.shapes.title.text = plan.get("title", paper_title)
        slide.placeholders[1].text = plan.get("subtitle", "Auto-generated from uploaded paper")

        slides = plan.get("slides", [])
        for item in slides:
            slide = prs.slides.add_slide(prs.slide_layouts[1])
            slide.shapes.title.text = item.get("title", "Slide")

            body = slide.shapes.placeholders[1].text_frame
            body.clear()

            bullets = item.get("bullets", [])
            for idx, bullet in enumerate(bullets):
                if idx == 0:
                    body.text = bullet
                    body.paragraphs[0].font.size = Pt(20)
                else:
                    p = body.add_paragraph()
                    p.text = bullet
                    p.level = 0
                    p.font.size = Pt(20)

        settings.presentations_dir.mkdir(parents=True, exist_ok=True)
        output_name = f"{paper_id}_{self._safe_filename(paper_title)}.pptx"
        output_path = settings.presentations_dir / output_name
        prs.save(str(output_path))
        return output_name