import sys
from sqlalchemy import text
from passlib.context import CryptContext
from database import get_db

# Bcrypt 암호화 세팅
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def create_user_directly():
    print("=== 🚀 tax.bluedeers.co.kr DB 계정 직접 생성 ===")
    username = input("생성할 아이디(username) 입력: ").strip()
    password = input("사용할 비밀번호(password) 입력: ").strip()
    email = input("이메일 입력 (생성 안 하려면 Enter): ").strip() or None

    if not username or not password:
        print("❌ 아이디와 비밀번호는 필수입니다.")
        return

    # 1. 비밀번호 해싱(암호화)
    hashed_password = pwd_context.hash(password)

    # 2. DB 세션 획득 및 SQL 실행
    db_gen = get_db()
    db = next(db_gen)

    try:
        # 중복 체크
        exists = db.execute(text("SELECT id FROM users WHERE username = :u"), {"u": username}).fetchone()
        if exists:
            print(f"❌ 이미 존재하는 아이디입니다. (ID: {exists[0]})")
            return

        # 인서트 실행
        db.execute(
            text("INSERT INTO users (username, hashed_password, email) VALUES (:u, :p, :e)"),
            {"u": username, "p": hashed_password, "e": email}
        )
        db.commit()
        print(f"🎉 계정 [{username}]이 DB에 성공적으로 직접 등록되었습니다!")
        
    except Exception as e:
        db.rollback()
        print(f"❌ 오류 발생: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    create_user_directly()
