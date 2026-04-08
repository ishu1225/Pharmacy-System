from sqlalchemy import Column, Integer, String, ForeignKey, Date
from database import Base

class Medicine(Base):
    __tablename__ = "medicines"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    category = Column(String)
    manufacturer = Column(String)

class Batch(Base):
    __tablename__ = "batches"

    id = Column(Integer, primary_key=True, index=True)
    medicine_id = Column(Integer, ForeignKey("medicines.id"))
    batch_no = Column(String)
    expiry_date = Column(Date)
    quantity = Column(Integer)
    price = Column(Integer)