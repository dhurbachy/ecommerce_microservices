import uuid
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from schemas import OrderCreate, OrderResponse
from services.order_service import OrderService
from aiokafka import AIOKafkaProducer
from kafka_client import get_kafka_producer
# Assume you have a session dependency injected from your database setup file
from database import get_db

router = APIRouter(prefix="/orders", tags=["Orders"])

@router.post(
    "/", 
    response_model=OrderResponse, 
    status_code=status.HTTP_201_CREATED,
    summary="Place Order (Asynchronous Checkout)"
)
async def place_order(
    payload: OrderCreate, 
    db: AsyncSession = Depends(get_db),
    producer:AIOKafkaProducer=Depends(get_kafka_producer)
):
    """
    Submits a checkout request. Creates an order entry locally in a PENDING state,
    and returns immediately while Kafka handles inventory checks in the background.
    """
    try:
        order = await OrderService.create_pending_order(payload=payload, db=db,producer=producer)
        return order
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not initialize order session: {str(e)}"
        )

@router.get(
    "/{order_id}", 
    response_model=OrderResponse,
    summary="Track Order Status"
)
async def get_order_status(
    order_id: uuid.UUID, 
    db: AsyncSession = Depends(get_db)
):
    """
    Used by frontends to pull state machine metrics (PENDING, PAID, CANCELLED)
    and display async verification failures directly to users.
    """
    order = await OrderService.get_order_by_id(order_id=order_id, db=db)
    
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} was not found."
        )
        
    return order

@router.get(
    "/customer/{customer_id}", 
    response_model=List[OrderResponse],
    summary="Get Customer Order History"
)
async def get_customer_history(
    customer_id: uuid.UUID, 
    db: AsyncSession = Depends(get_db)
):
    """
    Fetches the full lifecycle shopping history for a dedicated user account profile.
    """
    orders = await OrderService.get_orders_by_customer_id(customer_id=customer_id, db=db)
    return orders
