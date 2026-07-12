from sqlalchemy import Column,Float,String,Integer
from database import Base

class Order(Base):
    __tablename__="orders"

    id=Column(Integer,primary_key=True,index=True)
    status=Column(String,default="COMPLETED")
    