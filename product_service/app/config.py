from pydantic_settings import BaseSettings,SettingsConfigDict
from pathlib import Path
from pydantic import Field
BASE_DIR=Path(__file__).resolve().parent.parent.parent
ENV_FILE=BASE_DIR / ".env"
class OrderSettings(BaseSettings):

   APP_NAME:str="Order Services"
   ENVIRONMENT:str=Field(default="production",validation_alias="APP_ENV")

   BACKEND_HOST:str=Field(default="0.0.0.0",validation_alias="PRODUCT_BACKEND_HOST")
   BACKEND_PORT:int=Field(default=8001,validation_alias="PRODUCT_BACKEND_PORT")

   DATABASE_URL:str=Field(default="sqlite+aiosqlite:///./product.db",validation_alias="PRODUCT_DATABASE_URL")

   KAFKA_BOOTSTRAP_SERVERS:str=Field(default="localhost:9092",validation_alias="KAFKA_BOOTSTRAP_SERVERS")
   KAFKA_TOPIC:str=Field(default="product-events",validation_alias="KAFKA_PRODUCT_TOPIC")
   KAFKA_CONSUME_TOPIC:str=Field(default="order-events",validation_alias="KAFKA_ORDER_CONSUME_TOPIC")

   KAFKA_CONSUMER_GROUP_ID:str=Field(default="product-service-group",validation_alias="KAFKA_PRODUCT_CONSUMER_GROUP_ID")

   JWT_SECRET:str=Field(default="default_jwt_secret",validation_alias="JWT_SECRET")
   JWT_ALGORITHM:str=Field(default="HS256",validation_alias="JWT_ALGORITHM")
   ACCESS_TOKEN_EXPIRE_MINUTES:int=Field(default=15,validation_alias="ACCESS_TOKEN_EXPIRE_MINUTES")

   model_config=SettingsConfigDict(env_file=ENV_FILE,extra="ignore")



settings=OrderSettings()




