"""Seed an initial admin user. Run from the backend/ directory:

    python seed.py                 # admin / admin
    python seed.py myuser mypass
"""
import sys

from sqlmodel import Session, select

from app.db import engine, init_db
from app.models import User
from app.security import hash_password


def main() -> None:
    username = sys.argv[1] if len(sys.argv) > 1 else "admin"
    password = sys.argv[2] if len(sys.argv) > 2 else "admin"

    init_db()
    with Session(engine) as session:
        existing = session.exec(select(User).where(User.username == username)).first()
        if existing:
            print(f"User {username} already exists (id={existing.id}, admin={existing.is_admin}).")
            return
        user = User(username=username, hashed_password=hash_password(password), is_admin=True)
        session.add(user)
        session.commit()
        session.refresh(user)
        print(f"Created admin user {username} (id={user.id}).")


if __name__ == "__main__":
    main()
