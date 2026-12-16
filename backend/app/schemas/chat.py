from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    job_id: int = Field(..., gt=0)
    candidate_id: int | None = Field(default=None, gt=0)
    question: str = Field(..., min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be empty or whitespace-only")
        return value


class ChatResponse(BaseModel):
    answer: str
