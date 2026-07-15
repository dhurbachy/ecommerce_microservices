import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict
from models import OrderStatus, OrderCancellationReason

# --- INPUT SCHEMAS (Requests) ---

class OrderItemCreate(BaseModel):
    product_id: uuid.UUID
    quantity: int = Field(..., gt=0, description="Quantity ordered must be greater than zero")

class OrderCreate(BaseModel):
    customer_id: uuid.UUID
    items: List[OrderItemCreate] = Field(..., min_length=1, description="Orders must contain at least one item")


# --- OUTPUT SCHEMAS (Responses) ---

class OrderItemResponse(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    price_at_purchase: float
    quantity: int

    model_config = ConfigDict(from_attributes=True)

class OrderResponse(BaseModel):
    id: uuid.UUID
    customer_id: uuid.UUID
    status: OrderStatus
    total_amount: float
    cancellation_reason: OrderCancellationReason
    cancellation_detail: Optional[str] = None
    created_at: datetime
    items: List[OrderItemResponse]

    model_config = ConfigDict(from_attributes=True)
