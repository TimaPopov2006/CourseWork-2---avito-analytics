#!/usr/bin/env python3
import sys
sys.path.insert(0, '/project')

from database import SessionLocal
from models import AvitoAccount

db = SessionLocal()

try:
    # Найти все аккаунты с user_id="personal"
    accounts = db.query(AvitoAccount).filter(
        AvitoAccount.avito_user_id == "personal"
    ).all()

    if not accounts:
        print("Нет аккаунтов с user_id='personal'")
    else:
        print(f"Найдено {len(accounts)} аккаунтов с user_id='personal'")
        print("\nОбновляю на правильный ID (409589002)...\n")

        for account in accounts:
            print(f"  Аккаунт ID {account.id}:")
            print(f"    User ID (БД): {account.user_id}")
            print(f"    Старый Avito User ID: {account.avito_user_id}")

            account.avito_user_id = "409589002"
            print(f"    Новый Avito User ID: {account.avito_user_id}")

        db.commit()
        print(f"\n✅ {len(accounts)} аккаунтов обновлено успешно")

except Exception as e:
    print(f"❌ Ошибка: {e}")
    import traceback
    traceback.print_exc()

finally:
    db.close()
