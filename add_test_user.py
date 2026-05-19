#!/usr/bin/env python3
"""
Скрипт для добавления тестового пользователя в БД
"""

from database import SessionLocal, engine, Base
from models import User
from auth import get_password_hash

# Убедимся что таблицы созданы
Base.metadata.create_all(bind=engine)

db = SessionLocal()

try:
    # Проверить есть ли уже такой пользователь
    existing_user = db.query(User).filter(User.email == "test@example.com").first()

    if existing_user:
        print("✅ Пользователь уже существует!")
        print(f"   Email: {existing_user.email}")
        print(f"   Username: {existing_user.username}")
    else:
        # Создать нового пользователя
        user = User(
            username="testuser",
            email="test@example.com",
            password_hash=get_password_hash("test1234"),
            full_name="Test User",
            is_active=True
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        print("✅ Пользователь создан!")
        print(f"\n📋 Данные для входа:")
        print(f"   Email: test@example.com")
        print(f"   Password: test1234")
        print(f"\n🌐 Откройте http://localhost:8000")
        print(f"   И введите эти данные в форму входа")

except Exception as e:
    print(f"❌ Ошибка: {e}")
finally:
    db.close()
