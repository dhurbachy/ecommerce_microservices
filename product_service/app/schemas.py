import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, ConfigDict

# --- INPUT SCHEMAS (Requests) ---

class ProductCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=255, description="Product display name")
    sku: str = Field(..., min_length=3, max_length=64, description="Stock Keeping Unit identifier")
    description: Optional[str] = Field(None, description="Detailed item details and specs")
    price: float = Field(..., gt=0.00, description="Retail valuation price must be greater than zero")
    stock_quantity: int = Field(..., ge=0, description="Available baseline inventory volume count")
    category: str = Field(..., min_length=2, max_length=100, description="Store department division marker")

class ProductInventoryUpdate(BaseModel):
    # Used when Kafka events tell the service to reduce stock quantities
    quantity_delta: int = Field(..., description="Value adjustment modifier (can be negative for sales, positive for restock)")


# --- OUTPUT SCHEMAS (Responses) ---

class ProductResponse(BaseModel):
    id: uuid.UUID
    name: str
    sku: str
    description: Optional[str] = None
    price: float
    stock_quantity: int
    is_active: bool
    category: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
