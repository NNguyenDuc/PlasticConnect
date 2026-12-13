import random
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import engine, Base, get_db
from models import User, OtpCode
from auth import create_access_token, get_current_user, require_role

Base.metadata.create_all(bind=engine)

app = FastAPI(title="PLASTCONNECT Backend 3")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

VALID_ROLES = ["FACTORY", "WORKSHOP", "DEPOT"]


class SendOtpRequest(BaseModel):
    phone: str


class VerifyOtpRequest(BaseModel):
    phone: str
    code: str
    role: str = "WORKSHOP"
    name: str = ""


@app.get("/ping")
def ping():
    return {"message": "Server dang chay on dinh"}


@app.post("/auth/send-otp")
def send_otp(req: SendOtpRequest, db: Session = Depends(get_db)):
    code = str(random.randint(100000, 999999))
    expires_at = datetime.now() + timedelta(minutes=5)

    otp = OtpCode(phone=req.phone, code=code, expires_at=expires_at)
    db.add(otp)
    db.commit()

    print(f"=== OTP cho {req.phone}: {code} ===")
    return {"message": "Da gui ma OTP", "demo_otp": code}


@app.post("/auth/verify-otp")
def verify_otp(req: VerifyOtpRequest, db: Session = Depends(get_db)):
    if req.role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail="Vai tro phai la FACTORY, WORKSHOP hoac DEPOT")

    otp = (
        db.query(OtpCode)
        .filter(
            OtpCode.phone == req.phone,
            OtpCode.code == req.code,
            OtpCode.is_used == False
        )
        .order_by(OtpCode.id.desc())
        .first()
    )

    if not otp or otp.expires_at < datetime.now():
        raise HTTPException(status_code=400, detail="Ma OTP khong dung hoac da het han")

    otp.is_used = True

    user = db.query(User).filter(User.phone == req.phone).first()
    if not user:
        user = User(phone=req.phone, role=req.role, name=req.name)
        db.add(user)

    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.role)
    return {
        "access_token": token,
        "user": {
            "id": user.id,
            "phone": user.phone,
            "name": user.name,
            "role": user.role,
            "plan_type": user.plan_type
        }
    }


@app.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "phone": current_user.phone,
        "name": current_user.name,
        "role": current_user.role,
        "plan_type": current_user.plan_type
    }


@app.get("/factory-only")
def factory_only(current_user: User = Depends(require_role(["FACTORY"]))):
    return {"message": f"Chao Nha may {current_user.phone}, ban co quyen mo ky gom"}