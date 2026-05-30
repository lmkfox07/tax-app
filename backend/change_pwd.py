# change_pwd.py
from passlib.context import CryptContext
from sqlalchemy import text
from database import SessionLocal

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# 💡 변경할 계정 정보 입력
TARGET_USERNAME = "lmkfox"
NEW_PASSWORD = "@gkfkd120529" # 8자리 이상 추천

def change_password():
   db = SessionLocal()
   try:
       # 1. 새 비밀번호 해싱
       hashed_password = pwd_context.hash(NEW_PASSWORD)
       
       # 2. DB 업데이트
       sql = text("UPDATE users SET hashed_password = :p WHERE username = :u")
       result = db.execute(sql, {"p": hashed_password, "u": TARGET_USERNAME})
       db.commit()
       
       if result.rowcount > 0:
           print(f"🎉 {TARGET_USERNAME} 계정의 비밀번호가 성공적으로 변경되었습니다!")
       else:
           print(f"❌ {TARGET_USERNAME} 아이디를 찾을 수 없습니다.")
   except Exception as e:
       db.rollback()
       print(f"오류 발생: {e}")
   finally:
       db.close()

if __name__ == "__main__":
   change_password()
