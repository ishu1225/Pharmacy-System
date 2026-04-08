from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from database import engine, Base, SessionLocal
import models

app = FastAPI()

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Add medicine
@app.post("/medicine")
def add_medicine(name: str, category: str, manufacturer: str, db: Session = Depends(get_db)):
    med = models.Medicine(name=name, category=category, manufacturer=manufacturer)
    db.add(med)
    db.commit()
    db.refresh(med)
    return {"message": "Medicine added", "id": med.id}

# Add batch
@app.post("/batch")
def add_batch(medicine_id: int, batch_no: str, expiry_date: str, quantity: int, price: int, db: Session = Depends(get_db)):
    batch = models.Batch(
        medicine_id=medicine_id,
        batch_no=batch_no,
        expiry_date=expiry_date,
        quantity=quantity,
        price=price
    )
    db.add(batch)
    db.commit()
    return {"message": "Batch added"}

# View inventory
@app.get("/inventory")
def get_inventory(db: Session = Depends(get_db)):
    batches = db.query(models.Batch).all()
    return batches