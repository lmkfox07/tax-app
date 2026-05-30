import urllib.parse
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# 1. 패스워드나 아이디에 특수문자가 들어있다면 따로 변수로 뺍니다.
db_user = "taxuser"
db_password = "@1wndeo!"  # 특수문자가 포함된 비밀번호

# 2. urllib를 이용해 특수문자를 URL용 안전한 문자열로 강제 변환합니다.
safe_password = urllib.parse.quote_plus(db_password)

# 3. 인코딩된 비밀번호를 주소에 조립합니다.
DATABASE_URL = f"postgresql://{db_user}:{safe_password}@127.0.0.1:5432/tax_db"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
