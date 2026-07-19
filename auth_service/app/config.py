from pydantic_settings import BaseSettings,SettingsConfigDict
from pathlib import Path
from pydantic import Field
BASE_DIR=Path(__file__).resolve().parent.parent.parent
ENV_FILE=BASE_DIR / ".env"
class AuthSettings(BaseSettings):

    APP_NAME:str="Auth Services"
    ENVIRONMENT:str=Field(default="production",validation_alias="APP_ENV")
    BACKEND_HOST:str=Field(default="0.0.0.0",validation_alias="AUTH_BACKEND_HOST")
    BACKEND_PORT:int=Field(default=8003,validation_alias="AUTH_BACKEND_PORT")
    DATABASE_URL:str=Field(default="sqlite+aiosqlite:///./auth.db",validation_alias="AUTH_DATABASE_URL")
    JWT_SECRET: str = Field(validation_alias="JWT_SECRET")
    JWT_ALGORITHM: str = Field(default="HS256", validation_alias="JWT_ALGORITHM")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=60, validation_alias="ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    REFRESH_TOKEN_EXPIRE_MINUTES: int = Field(
        default=20160, validation_alias="REFRESH_TOKEN_EXPIRE_MINUTES"
    )
       
    model_config=SettingsConfigDict(env_file=ENV_FILE,extra="ignore")



settings=AuthSettings()