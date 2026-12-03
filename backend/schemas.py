from typing import Literal
from pydantic import BaseModel, Field


class LineItem(BaseModel):
    name: str = Field(description="Item or service name")
    quantity: int = Field(description="Quantity ordered or quoted")
    unit_price: float = Field(description="Price per unit in INR")
    benchmark_price: float = Field(description="Expected benchmark unit price in INR")


class ExtractedDocument(BaseModel):
    doc_type: Literal["quote", "invoice"] = Field(description="Whether document is a quote or invoice")
    vendor_name: str = Field(description="Vendor company name")
    department: Literal["IT", "Ops", "Marketing", "General"] = Field(description="Requesting department")
    po_quantity: int = Field(description="Quantity on matching Purchase Order if mentioned, else same as total line item quantity")
    line_items: list[LineItem] = Field(description="Extracted line items")
    total_amount: float = Field(description="Total amount in INR including taxes")


class PolicyResult(BaseModel):
    decision: Literal["AUTO_APPROVE", "NEGOTIATE", "ESCALATE_HITL"]
    requires_human_approval: bool
    reasons: list[str]
    counter_offer_message: str | None = None
    recommended_action: str


class AnalyzeResponse(BaseModel):
    request_id: str
    extracted: ExtractedDocument
    policy: PolicyResult
