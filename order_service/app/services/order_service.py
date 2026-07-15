import uuid
import json
import logging
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from models import Order, OrderItem, OrderStatus, OrderCancellationReason
from schemas import OrderCreate
from aiokafka import AIOKafkaProducer
from config import settings
# Initialize the logger for this service module
logger = logging.getLogger("uvicorn.error")

class OrderService:
    @staticmethod
    async def create_pending_order(payload: OrderCreate, db: AsyncSession,producer:AIOKafkaProducer) -> Order:
        """
        Creates a new Order in PENDING status, attaches its items with 
        placeholder snapshot values, saves to database, and triggers 
        the event hook for Kafka.
        """
        logger.info(f"Starting order initialization sequence for customer: {payload.customer_id}")
        
        try:
            new_order = Order(
                id=uuid.uuid4(),
                customer_id=payload.customer_id,
                status=OrderStatus.PENDING,
                total_amount=0.00,  # Computed later by Product Service via Kafka
                cancellation_reason=OrderCancellationReason.NONE,
                cancellation_detail=None
            )

            kafka_items=[]
            
            for item in payload.items:
                logger.debug(f"Appending line item - Product ID: {item.product_id}, Qty: {item.quantity}")
                order_item = OrderItem(
                    id=uuid.uuid4(),
                    product_id=item.product_id,
                    quantity=item.quantity,
                    product_name="Processing...",  # Overwritten asynchronously by Kafka
                    price_at_purchase=0.00         # Overwritten asynchronously by Kafka
                )
                new_order.items.append(order_item)
                kafka_items.append({
                    "product_id":str(item.product_id),
                    "quantity":item.quantity
                })
                
            db.add(new_order)
            
            logger.info("Writing order records to database (commit).")
            await db.commit()
            
            logger.info(f"Database write successful. Refreshing fields for Order ID: {new_order.id}")
            await db.refresh(new_order, ["items"])
            
            event_dict = {
            "event_type": "ORDER_CREATED",
            "order_id": str(new_order.id),
            "customer_id": str(new_order.customer_id),
            "items": kafka_items
             }
            
            event_bytes = json.dumps(event_dict).encode("utf-8")
            await producer.send_and_wait(
              topic=settings.KAFKA_TOPIC,
              value=event_bytes
            )
        
            
            logger.info(f"Order initialization sequence completed successfully for Order ID: {new_order.id}")
            return new_order

        except Exception as e:
            logger.error(f"CRITICAL: Failed inside create_pending_order block. Error: {str(e)}", exc_info=True)
            db.rollback()
            raise e

    @staticmethod
    async def get_order_by_id(order_id: uuid.UUID, db: AsyncSession) -> Optional[Order]:
        """
        Fetches a specific order from the database and eager loads its line items.
        """
        logger.info(f"Querying order details from database for Order ID: {order_id}")
        
        try:
            query = (
                select(Order)
                .where(Order.id == order_id)
                .options(selectinload(Order.items))
            )
            result = await db.execute(query)
            order = result.scalar_one_or_none()
            
            if order:
                logger.info(f"Successfully retrieved order details for Order ID: {order_id}")
            else:
                logger.warning(f"Order lookup completed. Order ID {order_id} does not exist in database.")
                
            return order
            
        except Exception as e:
            logger.error(f"Error executing database lookup for Order ID {order_id}: {str(e)}", exc_info=True)
            raise e

    @staticmethod
    async def get_orders_by_customer_id(customer_id: uuid.UUID, db: AsyncSession) -> List[Order]:
        """
        Retrieves all past orders submitted by a unique customer.
        """
        logger.info(f"Querying historical order index data for Customer ID: {customer_id}")
        
        try:
            query = (
                select(Order)
                .where(Order.customer_id == customer_id)
                .options(selectinload(Order.items))
                .order_by(Order.created_at.desc())
            )
            result = await db.execute(query)
            orders = list(result.scalars().all())
            
            logger.info(f"Found {len(orders)} order history records for Customer ID: {customer_id}")
            return orders
            
        except Exception as e:
            logger.error(f"Error fetching historical timeline records for Customer ID {customer_id}: {str(e)}", exc_info=True)
            raise e
