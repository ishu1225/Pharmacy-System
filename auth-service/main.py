from fastapi import FastAPI, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from database import engine, Base, SessionLocal
import models
from passlib.context import CryptContext
from jose import jwt
from datetime import datetime, timedelta
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

# 🔥 App first
app = FastAPI()

# 🔐 Config
SECRET_KEY = "mysecretkey"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

# 🔑 Password hashing
pwd_context = CryptContext(schemes=["bcrypt"])

# 🗄️ Create tables
Base.metadata.create_all(bind=engine)

# 📦 DB dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# 🎟️ Token generator
def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=60)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

# 🔍 Token verification
security = HTTPBearer() 
def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials   # 🔥 automatically extracts token
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except:
        raise HTTPException(status_code=401, detail="Invalid token")

# 🛡️ Protected route
@app.get("/protected")
def protected(user=Depends(verify_token)):
    return {
        "message": "You are authorized ✅",
        "user": user
    }

# 📝 Signup
@app.post("/signup")
def signup(name: str, email: str, password: str, role: str, db: Session = Depends(get_db)):
    hashed_password = pwd_context.hash(password)

    user = models.User(
        name=name,
        email=email,
        password=hashed_password,
        role=role
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {"message": "User created", "user_id": user.id}

# 🔑 Login
@app.post("/login")
def login(email: str, password: str, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == email).first()

    if not user:
        return {"error": "User not found"}

    if not pwd_context.verify(password, user.password):
        return {"error": "Wrong password"}

    token = create_access_token({"sub": user.email, "role": user.role})

    return {"access_token": token}

# 🏠 Home
@app.get("/")
def home():
    return {"message": "Auth Service Running 🚀"}