"""The structured output the LLM must return. Unknown fields are rejected.

There is deliberately no field for a risk level or score: the LLM only extracts.
"""

from pydantic import BaseModel, ConfigDict, Field


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1, max_length=300)
    # Must be copied exactly from the masked offer text; checked in code.
    quote: str = Field(min_length=1, max_length=600)


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: Claim | None = None
    role: Claim | None = None
    sender_domain: Claim | None = None
    links: list[Claim] = Field(default_factory=list, max_length=20)
    salary: Claim | None = None
    fees_requested: list[Claim] = Field(default_factory=list, max_length=20)
    documents_requested: list[Claim] = Field(default_factory=list, max_length=20)
    deadlines: list[Claim] = Field(default_factory=list, max_length=20)
    interview_process: Claim | None = None
