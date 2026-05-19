"""
Заглушка для интеграции с API Авито
В реальном приложении нужно получить OAuth2 credentials от Авито
"""

import random
from datetime import date, timedelta
from sqlalchemy.orm import Session
from models import Listing, DailyStat, AvitoAccount, User
from typing import List


async def import_listings_from_avito(db: Session, user: User) -> List[dict]:
    """
    Демо-импорт объявлений из Авито.
    В реальном приложении здесь будет настоящий API запрос.
    """

    # Проверить, есть ли подключение к Авито
    avito_account = db.query(AvitoAccount).filter(
        AvitoAccount.user_id == user.id
    ).first()

    if not avito_account or not avito_account.is_connected:
        raise Exception("Авито не подключен. Пожалуйста, авторизуйтесь через Авито.")

    # Демо-данные (в реальном приложении будут от API)
    demo_listings = [
        {
            "avito_listing_id": "1234567890",
            "title": "iPhone 13 Pro 256GB",
            "description": "Отличное состояние, все аксессуары",
            "category": "Электроника",
            "price": 45000,
            "region": "Москва",
            "views": 426,
            "contacts": 169,
            "favorites": 33
        },
        {
            "avito_listing_id": "1234567891",
            "title": "Ноутбук Lenovo ThinkPad",
            "description": "Рабочий ноутбук, батарея новая",
            "category": "Электроника",
            "price": 35000,
            "region": "Санкт-Петербург",
            "views": 89,
            "contacts": 12,
            "favorites": 5
        },
        {
            "avito_listing_id": "1234567892",
            "title": "iPad Air 2",
            "description": "Состояние хорошее",
            "category": "Электроника",
            "price": 18000,
            "region": "Москва",
            "views": 45,
            "contacts": 3,
            "favorites": 2
        }
    ]

    imported = []

    for demo_listing in demo_listings:
        # Проверить, есть ли уже такое объявление
        existing = db.query(Listing).filter(
            Listing.user_id == user.id,
            Listing.avito_listing_id == demo_listing["avito_listing_id"]
        ).first()

        if not existing:
            # Создать новое объявление
            listing = Listing(
                user_id=user.id,
                avito_listing_id=demo_listing["avito_listing_id"],
                title=demo_listing["title"],
                description=demo_listing["description"],
                category=demo_listing["category"],
                price=demo_listing["price"],
                region=demo_listing["region"],
                status="active"
            )
            db.add(listing)
            db.flush()

            # Добавить демо-статистику за последние 30 дней
            today = date.today()
            for i in range(30):
                current_date = today - timedelta(days=i)
                organic_v = random.randint(2, 20)
                promoted_v = random.randint(1, 15)

                stat = DailyStat(
                    listing_id=listing.id,
                    date=current_date,
                    organic_views=organic_v,
                    promoted_views=promoted_v,
                    total_views=organic_v + promoted_v,
                    contacts_phone=random.randint(0, 5),
                    contacts_chat=random.randint(0, 3),
                    total_contacts=random.randint(0, 8),
                    favorites=random.randint(0, 3)
                )
                db.add(stat)

            db.commit()
            imported.append(listing.id)

    return imported


async def get_avito_user_info(access_token: str) -> dict:
    """
    Получить информацию о пользователе Авито.
    В реальном приложении здесь API запрос к Авито.
    """

    # Заглушка - в реальном приложении здесь будет запрос к API
    return {
        "avito_user_id": "demo_user_" + access_token[:8],
        "name": "Demo User",
        "email": "user@avito.ru"
    }


def save_avito_token(db: Session, user_id: int, access_token: str, refresh_token: str = None):
    """Сохранить Авито токены"""

    avito_account = db.query(AvitoAccount).filter(
        AvitoAccount.user_id == user_id
    ).first()

    if avito_account:
        avito_account.access_token = access_token
        avito_account.refresh_token = refresh_token or avito_account.refresh_token
        avito_account.is_connected = True
        avito_account.last_sync = None
    else:
        avito_account = AvitoAccount(
            user_id=user_id,
            access_token=access_token,
            refresh_token=refresh_token,
            is_connected=True,
            avito_user_id="avito_" + access_token[:10]
        )
        db.add(avito_account)

    db.commit()
    return avito_account
