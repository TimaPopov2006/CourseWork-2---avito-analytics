#!/usr/bin/env python3
import sys
sys.path.insert(0, '/project')

from database import SessionLocal
from models import AvitoAccount

db = SessionLocal()

try:
    # Удалить все аккаунты с user_id="personal"
    accounts = db.query(AvitoAccount).filter(
        AvitoAccount.avito_user_id == "personal"
    ).all()

    if accounts:
        print(f"Удаляю {len(accounts)} аккаунтов с user_id='personal'...")
        for account in accounts:
            db.delete(account)
            print(f"  Удален аккаунт ID {account.id}")
        db.commit()
        print("OK")
    else:
        print("Нет аккаунтов для удаления")

except Exception as e:
    print(f"Error: {e}")

finally:
    db.close()
