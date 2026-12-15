"""The structured output the LLM must return. Unknown fields are rejected.

There is deliberately no field for a risk level or score: the LLM only extracts.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1, max_length=300)
    # Must be copied exactly from the masked offer text; checked in code.
    quote: str = Field(min_length=1, max_length=600)


class PaymentClaim(BaseModel):
    """One mention of money changing hands. Code verifies it before any rule may use it."""

    model_config = ConfigDict(extra="forbid")

    payer: Literal["candidate", "employer", "unclear"]
    receiver: Literal["employer", "candidate", "third_party", "unclear"]
    # Whole rupees, or null when the text names no amount.
    amount_inr: int | None = Field(default=None, ge=1, le=10_000_000)
    reason: str = Field(min_length=1, max_length=100)
    stage: Literal["before_joining", "after_joining", "unclear"]
    # True when the text says this payment is NOT required ("we never charge a fee").
    negated: bool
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
    payments: list[PaymentClaim] = Field(default_factory=list, max_length=20)
