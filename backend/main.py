from fastapi import FastAPI, Depends, HTTPException, status, Form, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.security import OAuth2PasswordBearer
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from datetime import date, datetime, timedelta, timezone
from typing import Optional, List
from sqlalchemy.orm import Session
from sqlalchemy import text
import io
import csv
import os
import uuid
from passlib.context import CryptContext
from jose import JWTError, jwt
from database import get_db

app = FastAPI(
    title="종소세 AI 자동화 경비 관리 시스템",
    docs_url=None,
    redoc_url=None
)

# [CORS 설정] HTTPS 보안 정책(Credentials) 적용을 위한 명시적 허용
ALLOWED_ORIGINS = [
    "http://tax.bluedeers.co.kr:5173",
    "http://tax.bluedeers.co.kr:8000",
    "http://tax.bluedeers.co.kr",
    "https://tax.bluedeers.co.kr",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS, 
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],  
    allow_headers=["Content-Type", "Authorization", "Accept", "X-Requested-With"],
)

# [영수증 저장 설정]
UPLOAD_DIR = "static/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# --- [ 보안 및 JWT 설정 ] ---
SECRET_KEY = "bluedeers_tax_secret_key_secure_1234!_super_strong_secret_key" 
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Swagger용 스키마 유지 (필요시 호출 대비용, 유효성 예외 처리 연동)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/login", auto_error=False)

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception:
        return False

def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    # 파이썬 최신 표준 타임존 규격 준수 (utcnow 대치)
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": int(expire.timestamp())}) 
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

# 💡 [핵심 수정] HTTPS 환경의 Authorization 헤더 및 쿠키 세션을 동시 지원하는 사용자 추출기
def get_current_user_id(request: Request, db: Session = Depends(get_db)) -> int:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="인증 자격 증명이 유효하지 않거나 만료되었습니다. HTTPS 세션을 확인하세요.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    token = None
    
    # 1. 우선 HTTP 헤더에서 Bearer 토큰 조회
    authorization: str = request.headers.get("Authorization")
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1]
        
    # 2. 헤더에 없다면 HTTPS 쿠키(access_token)에서 조회
    if not token:
        token = request.cookies.get("access_token")
        
    if not token:
        raise credentials_exception
        
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: int = payload.get("user_id")
        if user_id is None:
            raise credentials_exception
        return user_id
    except JWTError:
        raise credentials_exception

# --- [ 데이터 검증 모델 ] ---
class UserRegister(BaseModel):
    username: str
    password: str
    email: Optional[str] = "" 

class Token(BaseModel):
    access_token: str
    token_type: str

class ExpenseResponse(BaseModel):
    id: int
    date: date
    store_name: str
    amount: int
    category_name: Optional[str]
    risk_level: str
    risk_reason: Optional[str]
    receipt_url: Optional[str] = None


# --- [ AI 자동 분류 및 위험 판별 엔진 ] ---
def analyze_expense(store_name: str, db: Session):
    ai_rule = db.execute(
        text("SELECT category_id FROM ai_rules WHERE :store_name LIKE '%' || keyword || '%' LIMIT 1"),
        {"store_name": store_name}
    ).fetchone()
    category_id = ai_rule[0] if ai_rule else None

    risk_rule = db.execute(
        text("SELECT risk_level, reason FROM risk_rules WHERE :store_name LIKE '%' || keyword || '%' LIMIT 1"),
        {"store_name": store_name}
    ).fetchone()

    if risk_rule:
        risk_level, risk_reason = risk_rule[0], risk_rule[1]
    else:
        risk_level, risk_reason = "정상", "특이사항 없음"

    return category_id, risk_level, risk_reason


# --- [ API 엔드포인트 라우터 ] ---

# 1. 회원가입 API
@app.post("/api/register")
def register_user(user: UserRegister, db: Session = Depends(get_db)):
    exists = db.execute(text("SELECT id FROM users WHERE username = :u"), {"u": user.username}).fetchone()
    if exists:
        raise HTTPException(status_code=400, detail="이미 존재하는 아이디입니다.")
    
    hashed = hash_password(user.password)
    safe_email = user.email if user.email else "no_email@tax.com"
    
    try:
        db.execute(
            text("INSERT INTO users (username, hashed_password, email) VALUES (:u, :p, :e)"),
            {"u": user.username, "p": hashed, "e": safe_email}
        )
        db.commit()
    except Exception:
        db.rollback()
        try:
            db.execute(
                text("INSERT INTO users (username, hashed_password) VALUES (:u, :p)"),
                {"u": user.username, "p": hashed}
            )
            db.commit()
        except Exception as inner_error:
            db.rollback()
            raise HTTPException(status_code=500, detail=f"데이터베이스 저장 실패: {str(inner_error)}")
            
    return {"message": "회원가입이 완료되었습니다."}

# 2. 로그인 API
@app.post("/api/login", response_model=Token)
def login_for_access_token(
    username: str = Form(...), 
    password: str = Form(...), 
    db: Session = Depends(get_db)
):
    user = db.execute(
        text("SELECT id, username, hashed_password FROM users WHERE username = :u"), 
        {"u": username}
    ).fetchone()
    
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="아이디 또는 비밀번호가 올바르지 않습니다.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = create_access_token(data={"sub": user.username, "user_id": user.id})
    return {"access_token": token, "token_type": "bearer"}

# 3. 지출 내역 등록 API
@app.post("/api/expenses", response_model=ExpenseResponse)
async def create_expense(
    date: str = Form(...),
    store_name: str = Form(...),
    amount: int = Form(...),
    detail_item: Optional[str] = Form(None),
    payment_method: Optional[str] = Form("카드"),
    has_proof: bool = Form(True),
    receipt_file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user_id)
):
    saved_file_url = None
    if receipt_file and receipt_file.filename:
        file_ext = os.path.splitext(receipt_file.filename)[1]
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        file_path = os.path.join(UPLOAD_DIR, unique_filename)
        
        content = await receipt_file.read()
        with open(file_path, "wb") as f:
            f.write(content)
        
        saved_file_url = f"/static/uploads/{unique_filename}"

    category_id, risk_level, risk_reason = analyze_expense(store_name, db)
    
    sql = text("""
        INSERT INTO expenses (
            date, detail_item, amount, payment_method, store_name, 
            has_proof, category_id, risk_level, risk_reason, user_id, receipt_url
        ) VALUES (
            :date, :detail_item, :amount, :payment_method, :store_name, 
            :has_proof, :category_id, :risk_level, :risk_reason, :user_id, :receipt_url
        ) RETURNING id;
    """)
    
    result = db.execute(sql, {
        "date": date,
        "detail_item": detail_item,
        "amount": amount,
        "payment_method": payment_method,
        "store_name": store_name,
        "has_proof": has_proof,
        "category_id": category_id,
        "risk_level": risk_level,
        "risk_reason": risk_reason,
        "user_id": current_user_id,
        "receipt_url": saved_file_url
    })
    db.commit()
    new_id = result.fetchone()[0]
    return get_expense_by_id(new_id, current_user_id, db)

# 4. 전체 지출 목록 조회 API
@app.get("/api/expenses", response_model=List[ExpenseResponse])
def read_expenses(db: Session = Depends(get_db), current_user_id: int = Depends(get_current_user_id)):
    sql = text("""
        SELECT e.id, e.date, e.store_name, e.amount, c.name as category_name, e.risk_level, e.risk_reason, e.receipt_url
        FROM expenses e
        LEFT JOIN categories c ON e.category_id = c.id
        WHERE e.user_id = :user_id
        ORDER BY e.date DESC;
    """)
    results = db.execute(sql, {"user_id": current_user_id}).fetchall()
    return [
        ExpenseResponse(
            id=r.id, date=r.date, store_name=r.store_name, amount=r.amount,
            category_name=r.category_name, risk_level=r.risk_level, risk_reason=r.risk_reason,
            receipt_url=r.receipt_url
        ) for r in results
    ]

# 5. 대시보드 요약 통계 API
@app.get("/api/dashboard/summary")
def get_dashboard_summary(db: Session = Depends(get_db), current_user_id: int = Depends(get_current_user_id)):
    summary_sql = text("""
        SELECT 
            COALESCE(SUM(amount), 0) as total_expenses,
            COUNT(CASE WHEN risk_level IN ('높음', '매우 높음') THEN 1 END) as risk_count,
            COUNT(CASE WHEN has_proof = FALSE THEN 1 END) as no_proof_count
        FROM expenses
        WHERE user_id = :user_id;
    """)
    summary_res = db.execute(summary_sql, {"user_id": current_user_id}).fetchone()
    
    category_sql = text("""
        SELECT c.name, COALESCE(SUM(e.amount), 0) as total
        FROM categories c
        LEFT JOIN expenses e ON c.id = e.category_id AND e.user_id = :user_id
        GROUP BY c.name;
    """)
    category_res = db.execute(category_sql, {"user_id": current_user_id}).fetchall()
    category_data = {row.name: row.total for row in category_res}

    base_revenue = 50000000 
    expected_income = max(0, base_revenue - summary_res.total_expenses)

    return {
        "total_expenses": summary_res.total_expenses,
        "risk_count": summary_res.risk_count,
        "no_proof_count": summary_res.no_proof_count,
        "expected_income": expected_income,
        "category_totals": category_data
    }

# 6. 홈택스 규격 CSV 다운로드 API
@app.get("/api/export/hometax")
def export_hometax_csv(db: Session = Depends(get_db), current_user_id: int = Depends(get_current_user_id)):
    sql = text("""
        SELECT e.date, e.store_name, e.amount, c.name as category_name, e.payment_method
        FROM expenses e
        LEFT JOIN categories c ON e.category_id = c.id
        WHERE e.user_id = :user_id
        ORDER BY e.date ASC;
    """)
    rows = db.execute(sql, {"user_id": current_user_id}).fetchall()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["지출날짜", "거래처명", "금액", "세무과목(카테고리)", "결제수단"])
    
    for r in rows:
        writer.writerow([r.date, r.store_name, r.amount, r.category_name or "미분류", r.payment_method])
        
    output.seek(0)
    response = StreamingResponse(
        io.BytesIO(output.read().encode('utf-8-sig')), 
        media_type="text/csv"
    )
    response.headers["Content-Disposition"] = "attachment; filename=hometax_upload_auto.csv"
    return response

def get_expense_by_id(expense_id: int, user_id: int, db: Session):
    sql = text("""
        SELECT e.id, e.date, e.store_name, e.amount, c.name as category_name, e.risk_level, e.risk_reason, e.receipt_url
        FROM expenses e
        LEFT JOIN categories c ON e.category_id = c.id
        WHERE e.id = :id AND e.user_id = :user_id;
    """)
    r = db.execute(sql, {"id": expense_id, "user_id": user_id}).fetchone()
    if not r:
        raise HTTPException(status_code=404, detail="Not Found")
    return ExpenseResponse(
        id=r.id, date=r.date, store_name=r.store_name, amount=r.amount,
        category_name=r.category_name, risk_level=r.risk_level, risk_reason=r.risk_reason,
        receipt_url=r.receipt_url
    )
