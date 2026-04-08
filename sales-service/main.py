from fastapi import FastAPI, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from database import engine, Base, SessionLocal
import models
from sqlalchemy import asc
from datetime import datetime, timedelta, date
import logging
import os
from jose import jwt
from openai import OpenAI

# =========================
# CONFIG
# =========================
SECRET_KEY = "mysecretkey"
ALGORITHM = "HS256"

# DeepSeek Client
client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com"
)

logging.basicConfig(level=logging.INFO)

app = FastAPI()
Base.metadata.create_all(bind=engine)

# =========================
# DB
# =========================
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# =========================
# AUTH + RBAC
# =========================
def verify_token(authorization: str = Header(None)):
    if not authorization:
        raise HTTPException(401, "Authorization header missing")

    try:
        token = authorization.split(" ")[1]
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except:
        raise HTTPException(401, "Invalid token")

def require_role(role: str):
    def checker(user=Depends(verify_token)):
        if user.get("role") != role:
            raise HTTPException(403, "Access denied")
        return user
    return checker

# =========================
# SELL (FIFO)
# =========================
@app.post("/sell")
def sell(medicine_id: int, quantity: int,
         db: Session = Depends(get_db),
         user=Depends(require_role("pharmacist"))):

    if quantity <= 0:
        raise HTTPException(400, "Invalid quantity")

    batches = db.query(models.Batch)\
        .filter(models.Batch.medicine_id == medicine_id)\
        .order_by(asc(models.Batch.expiry_date))\
        .all()

    if not batches:
        raise HTTPException(404, "No stock")

    remaining = quantity
    sale = models.Sale()
    db.add(sale)
    db.commit()
    db.refresh(sale)

    for batch in batches:
        if remaining <= 0:
            break

        used = min(batch.quantity, remaining)
        batch.quantity -= used

        db.add(models.SaleItem(
            sale_id=sale.id,
            batch_id=batch.id,
            quantity=used
        ))

        remaining -= used

    if remaining > 0:
        raise HTTPException(400, "Not enough stock")

    db.commit()
    logging.info(f"Sale created: {sale.id}")

    return {"sale_id": sale.id}

# =========================
# INVOICE
# =========================
@app.get("/invoice/{sale_id}")
def invoice(sale_id: int, db: Session = Depends(get_db)):

    items = db.query(models.SaleItem)\
        .filter(models.SaleItem.sale_id == sale_id).all()

    if not items:
        raise HTTPException(404, "Not found")

    total = 0
    result = []

    for item in items:
        batch = db.query(models.Batch).filter(models.Batch.id == item.batch_id).first()

        if not batch:
            continue

        amount = item.quantity * batch.price
        total += amount

        result.append({
            "batch": batch.batch_no,
            "qty": item.quantity,
            "price": batch.price,
            "amount": amount
        })

    return {"items": result, "total": total}

# =========================
# REVENUE
# =========================
@app.get("/revenue")
def revenue(time_range: str = "all",
            db: Session = Depends(get_db),
            user=Depends(require_role("manager"))):

    now = datetime.utcnow()

    if time_range == "week":
        start = now - timedelta(days=7)
    elif time_range == "month":
        start = now - timedelta(days=30)
    elif time_range == "year":
        start = now - timedelta(days=365)
    else:
        start = None

    sales = db.query(models.Sale).all() if not start else \
        db.query(models.Sale).filter(models.Sale.created_at >= start).all()

    total = 0

    for s in sales:
        items = db.query(models.SaleItem).filter(models.SaleItem.sale_id == s.id).all()
        for i in items:
            b = db.query(models.Batch).filter(models.Batch.id == i.batch_id).first()
            if b:
                total += i.quantity * b.price

    return {"total_revenue": total}

# =========================
# REORDER
# =========================
@app.get("/reorder")
def reorder(db: Session = Depends(get_db),
            user=Depends(require_role("admin"))):

    batches = db.query(models.Batch).filter(models.Batch.quantity < 20).all()

    return [
        {
            "medicine_id": b.medicine_id,
            "current_stock": b.quantity,
            "suggested_order": max(0, 100 - b.quantity)
        }
        for b in batches
    ]

# =========================
# ALERTS
# =========================
@app.get("/low-stock")
def low_stock(db: Session = Depends(get_db)):
    return db.query(models.Batch).filter(models.Batch.quantity < 20).all()

@app.get("/expiring-soon")
def expiry(db: Session = Depends(get_db)):
    today = date.today()
    return db.query(models.Batch)\
        .filter(models.Batch.expiry_date <= today + timedelta(days=30)).all()

# =========================
# AI (DEEPSEEK) 🔥
# =========================
@app.get("/ask")
def ask(question: str, db: Session = Depends(get_db)):

    batches = db.query(models.Batch).all()

    context = "\n".join(
        f"Medicine {b.medicine_id}, qty {b.quantity}, expiry {b.expiry_date}"
        for b in batches
    )

    prompt = f"""
    You are a pharmacy assistant.

    Inventory:
    {context}

    Answer clearly:
    {question}
    """

    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "You are a pharmacy assistant."},
                {"role": "user", "content": prompt}
            ]
        )

        return {
            "answer": response.choices[0].message.content
        }

    except Exception as e:
        logging.error(f"DeepSeek error: {str(e)}")
        return {
            "answer": "AI unavailable, please check /low-stock or /reorder endpoints"
        }