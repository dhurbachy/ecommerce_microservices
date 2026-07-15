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

   DATABASE_URL:str=Field(default="sqlite:///./product_service.db",validation_alias="PRODUCT_DATABASE_URL")
   JWT_SECRET:str=Field(default="default_jwt_secret",validation_alias="JWT_SECRET")
   JWT_ALGORITHM:str=Field(default="HS256",validation_alias="JWT_ALGORITHM")
   ACCESS_TOKEN_EXPIRE_MINUTES:int=Field(default=15,validation_alias="ACCESS_TOKEN_EXPIRE_MINUTES")

   model_config=SettingsConfigDict(env_file=ENV_FILE,extra="ignore")



settings=OrderSettings()




