import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from schemas import ProductCreate, ProductResponse, ProductInventoryUpdate
from services.product_service import ProductService

# Injected from the Product Service's own isolated database configuration module
from database import get_db  
bearer_scheme = HTTPBearer()

router = APIRouter(prefix="/products", tags=["Products"],dependencies=[Depends(bearer_scheme)])

@router.post(
    "/", 
    response_model=ProductResponse, 
    status_code=status.HTTP_201_CREATED,
    summary="Add a New Product to Catalog"
)
async def add_product(
    payload: ProductCreate, 
    db: AsyncSession = Depends(get_db)
):
    try:
        product = await ProductService.create_product(payload=payload, db=db)
        return product
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to process catalog registration: {str(e)}"
        )

@router.get(
    "/{product_id}", 
    response_model=ProductResponse,
    summary="Retrieve Product Details"
)
async def get_product(
    product_id: uuid.UUID, 
    db: AsyncSession = Depends(get_db)
):
    product = await ProductService.get_product_by_id(product_id=product_id, db=db)
    
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} does not exist inside our active catalogs."
        )
    return product

@router.patch(
    "/{product_id}/stock", 
    response_model=ProductResponse,
    summary="Manual Stock Level Update (Admin Override)"
)
async def adjust_stock(
    product_id: uuid.UUID,
    payload: ProductInventoryUpdate,
    db: AsyncSession = Depends(get_db)
):
    """
    Allows warehouse administrators to manually alter stock numbers directly.
    Note: For regular customer orders, Kafka background consumers will skip this endpoint
    and invoke the service level code directly for better performance.
    """
    try:
        product = await ProductService.update_inventory_stock(
            product_id=product_id, 
            quantity_delta=payload.quantity_delta, 
            db=db
        )
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Target item matching ID {product_id} could not be resolved."
            )
        return product
    except ValueError as val_error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(val_error)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal database update failure encountered: {str(e)}"
        )
