from sqlalchemy import Column, Integer, String, ForeignKey, Date, DateTime
from database import Base
from datetime import datetime

class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    category = Column(String)
    manufacturer = Column(String)

class Batch(Base):
    __tablename__ = "batches"

    id = Column(Integer, primary_key=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id"))
    batch_no = Column(String)
    expiry_date = Column(Date)
    quantity = Column(Integer)
    price = Column(Integer)

class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class SaleItem(Base):
    __tablename__ = "sale_items"

    id = Column(Integer, primary_key=True)
    sale_id = Column(Integer, ForeignKey("sales.id"))
    batch_id = Column(Integer, ForeignKey("batches.id"))
    quantity = Column(Integer)