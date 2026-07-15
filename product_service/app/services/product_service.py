import uuid
import logging
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from models import Product
from schemas import ProductCreate

logger = logging.getLogger("uvicorn.error")

class ProductService:
    @staticmethod
    async def create_product(payload: ProductCreate, db: AsyncSession) -> Product:
        """
        Registers a new product into the catalog database with initial stock volumes.
        """
        logger.info(f"Catalog: Registering new product listing with SKU: {payload.sku}")
        
        try:
            new_product = Product(
                id=uuid.uuid4(),
                name=payload.name,
                sku=payload.sku,
                description=payload.description,
                price=payload.price,
                stock_quantity=payload.stock_quantity,
                category=payload.category,
                is_active=True
            )
            
            db.add(new_product)
            await db.commit()
            await db.refresh(new_product)
            
            logger.info(f"Catalog: Successfully added Product ID: {new_product.id}")
            return new_product
            
        except Exception as e:
            logger.error(f"Catalog: Failed to save product listing. Error: {str(e)}", exc_info=True)
            await db.rollback()
            raise e

    @staticmethod
    async def get_product_by_id(product_id: uuid.UUID, db: AsyncSession) -> Optional[Product]:
        """
        Fetches an individual product listing using its system UUID.
        """
        logger.info(f"Catalog: Searching record index for Product ID: {product_id}")
        query = select(Product).where(Product.id == product_id)
        result = await db.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def update_inventory_stock(product_id: uuid.UUID, quantity_delta: int, db: AsyncSession) -> Optional[Product]:
        """
        Modifies stock levels safely inside a database transaction.
        Can pass a negative number to reduce stock for an order, 
        or a positive number to add stock during a warehouse replenishment.
        """
        logger.info(f"Inventory: Applying delta adjustment ({quantity_delta}) to Product ID: {product_id}")
        
        try:
            product = await ProductService.get_product_by_id(product_id, db)
            if not product:
                logger.warning(f"Inventory: Product ID {product_id} not found. Skipping delta update.")
                return None
                
            # Business rule validation: Prevent inventory levels from dropping below zero
            new_stock = product.stock_quantity + quantity_delta
            if new_stock < 0:
                raise ValueError(f"Insufficient stock. Cannot reduce inventory below 0. Current: {product.stock_quantity}")
                
            product.stock_quantity = new_stock
            await db.commit()
            await db.refresh(product)
            
            logger.info(f"Inventory: Product ID {product_id} updated successfully. New balance: {product.stock_quantity}")
            return product
            
        except Exception as e:
            logger.error(f"Inventory: Transaction crashed during stock update. Error: {str(e)}", exc_info=True)
            await db.rollback()
            raise e
