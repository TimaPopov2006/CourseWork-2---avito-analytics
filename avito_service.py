import requests
import json
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from models import AvitoAccount, Listing, DailyStat
from database import SessionLocal

# Avito API endpoints
AVITO_API_URL = "https://api.avito.ru"
AVITO_TOKEN_URL = f"{AVITO_API_URL}/token/"
AVITO_ITEMS_URL = f"{AVITO_API_URL}/core/v1/items"
AVITO_STATS_URL = f"{AVITO_API_URL}/stats/v1/accounts"

# Credentials
CLIENT_ID = "KVkw--ps6O-PDWQUBvIm"
CLIENT_SECRET = "LhqjpmthozHaCZDQr8-YwIGSdDw16ljWhUsvp7XU"


def get_access_token(client_id: str = None, client_secret: str = None) -> dict:
    """Получить access token используя client_credentials

    Args:
        client_id (str, optional): Client ID для Avito API. Если не передан, использует константу.
        client_secret (str, optional): Client Secret для Avito API. Если не передан, использует константу.
    """
    try:
        # Использовать переданные ключи или константы по умолчанию
        use_client_id = client_id or CLIENT_ID
        use_client_secret = client_secret or CLIENT_SECRET

        print("\n=== ПОЛУЧЕНИЕ ТОКЕНА ===")
        print(f"URL: {AVITO_TOKEN_URL}")
        print(f"Отправляю: grant_type=client_credentials")
        print(f"CLIENT_ID: {use_client_id[:20]}...")

        response = requests.post(
            AVITO_TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": use_client_id,
                "client_secret": use_client_secret
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"}
        )
        print(f"Статус ответа: {response.status_code}")
        print(f"Ответ от API: {response.text}")

        response.raise_for_status()
        data = response.json()
        print(f"✅ Токен получен: {data.get('access_token', 'ERROR')[:50]}...")
        return data
    except Exception as e:
        print(f"❌ Ошибка при получении токена: {e}")
        if 'response' in locals():
            print(f"Полный ответ: {response.text}")
        return None


def get_items_from_avito(access_token: str, user_id: str = None, per_page: int = 50) -> list:
    """Получить список объявлений из Avito"""
    try:
        print("\n=== ПОЛУЧЕНИЕ ОБЪЯВЛЕНИЙ ===")
        print(f"Токен: {access_token[:50]}...")
        print(f"User ID: {user_id}")
        print(f"Параметры: per_page={per_page}, status=active")

        # Попробуем два варианта: с user_id и без
        endpoints = []
        if user_id and user_id != "personal":
            endpoints.append(f"{AVITO_API_URL}/core/v1/accounts/{user_id}/items")
        endpoints.append(f"{AVITO_API_URL}/core/v1/items")

        for base_url in endpoints:
            print(f"\nПопытка: {base_url}")
            all_items = []
            page = 1

            while True:
                url = base_url
                headers = {
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json"
                }
                params = {
                    "per_page": per_page,
                    "page": page,
                    "status": "active"
                }

                print(f"  Запрос страница {page}")

                response = requests.get(url, headers=headers, params=params)

                print(f"  Статус: {response.status_code}")
                print(f"  Ответ (первые 300 символов): {response.text[:300]}")

                if response.status_code != 200:
                    print(f"  ❌ Ошибка API: {response.status_code}, пробую следующий endpoint")
                    break

                data = response.json()
                print(f"  Ключи ответа: {list(data.keys())}")

                # API возвращает "resources" вместо "items"
                if "resources" in data:
                    resources = data["resources"]
                    count = len(resources)
                    print(f"  Найдено объявлений: {count}")
                    all_items.extend(resources)

                    if count < per_page:
                        print(f"  Это последняя страница (объявлений {count} < {per_page})")
                        break
                    page += 1
                elif "items" in data:
                    count = len(data["items"])
                    print(f"  Найдено объявлений: {count}")
                    all_items.extend(data["items"])

                    if count < per_page:
                        print(f"  Это последняя страница (объявлений {count} < {per_page})")
                        break
                    page += 1
                else:
                    print(f"  ❌ В ответе нет ключей 'resources' или 'items'. Ключи: {list(data.keys())}")
                    break

            if all_items:
                print(f"✅ Всего получено объявлений: {len(all_items)}")
                return all_items

        print(f"⚠️ Объявлений не найдено")
        return []

    except Exception as e:
        print(f"❌ Ошибка при получении объявлений: {e}")
        import traceback
        traceback.print_exc()
        return []


def get_item_stats(access_token: str, user_id: str = None, item_ids: list = None, days: int = 250, start_date_str: str = None, end_date_str: str = None) -> dict:
    """Получить статистику по объявлениям из Avito

    Args:
        access_token: Access token для Avito API
        user_id: User ID в Avito
        item_ids: Список ID объявлений (игнорируется - Avito возвращает все объявления за период)
        days: Количество дней (если start_date_str не указан). По умолчанию 270 дней (макс)
        start_date_str: Начальная дата в формате YYYY-MM-DD (опционально)
        end_date_str: Конечная дата в формате YYYY-MM-DD (опционально)

    Примечание: Avito API возвращает статистику для ВСЕ объявления за период в одном запросе.
    Параметр item_ids существует для совместимости с кодом, но не отправляется в Avito.
    """
    if item_ids is None:
        item_ids = []

    try:
        # Использовать переданные даты или рассчитать по дням
        if start_date_str and end_date_str:
            start_date = datetime.fromisoformat(start_date_str).date()
            end_date = datetime.fromisoformat(end_date_str).date()
        else:
            end_date = datetime.now().date()
            start_date = end_date - timedelta(days=days)
    except Exception as e:
        print(f"❌ Ошибка при парсинге дат: {e}")
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=days)

    try:
        print("\n" + "="*80)
        print("ПОЛУЧЕНИЕ СТАТИСТИКИ ИЗ AVITO")
        print("="*80)
        print(f"User ID: {user_id}")
        print(f"Access Token: {access_token[:40]}...")
        print(f"Период: {start_date} до {end_date}")
        print(f"Дней: {(end_date - start_date).days}")

        if not user_id:
            print("❌ ОШИБКА: user_id обязателен для получения статистики")
            return None

        # Правильный эндпоинт для получения статистики
        url = f"{AVITO_STATS_URL}/{user_id}/items"
        print(f"\nЭндпоинт: {url}")

        # Payload только с датами (item_ids не требуется)
        payload = {
            "dateFrom": start_date.isoformat(),
            "dateTo": end_date.isoformat()
        }

        print(f"\nPayload (тело запроса):")
        print(json.dumps(payload, indent=2, ensure_ascii=False))

        print(f"\nОтправляю POST запрос к Avito...")
        response = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=10
        )

        print(f"HTTP Статус: {response.status_code}")
        print(f"Ответ (первые 1000 символов):")
        print(response.text[:1000])

        if response.status_code in [200, 201]:
            data = response.json()
            print(f"\n✅ СТАТИСТИКА УСПЕШНО ПОЛУЧЕНА (HTTP {response.status_code})")
            print(f"\nСтруктура ответа (ключи): {list(data.keys())}")

            if "result" in data:
                print(f"✓ Ключ 'result' найден")
                result = data["result"]
                print(f"  Ключи в result: {list(result.keys())}")

                if "items" in result:
                    items_list = result["items"]
                    print(f"\n✓ Ключ 'items' найден")
                    print(f"  Объявлений в ответе: {len(items_list)}")

                    total_stats = 0
                    for idx, item in enumerate(items_list[:3]):  # Показать первые 3
                        item_id = item.get("itemId")
                        stats_list = item.get("stats", [])
                        total_stats += len(stats_list)
                        print(f"\n  Объявление {idx + 1}:")
                        print(f"    Item ID: {item_id}")
                        print(f"    Записей статистики: {len(stats_list)}")
                        if stats_list:
                            first_stat = stats_list[0]
                            last_stat = stats_list[-1]
                            print(f"    Первая дата: {first_stat.get('date')}")
                            print(f"    Последняя дата: {last_stat.get('date')}")

                    if len(items_list) > 3:
                        print(f"\n  ... и ещё {len(items_list) - 3} объявлений")

                    print(f"\n📊 ИТОГО: {len(items_list)} объявлений, {total_stats} записей статистики")
                else:
                    print(f"\n⚠️  Ключ 'items' не найден в result")
            else:
                print(f"\n⚠️  Ключ 'result' не найден в ответе")

            return data
        else:
            print(f"❌ Ошибка API: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Ошибка от API: {error_data}")
            except:
                print(f"Ответ: {response.text}")
            return None

    except requests.exceptions.Timeout:
        print(f"❌ Timeout при запросе к Avito API")
        return None
    except Exception as e:
        print(f"❌ Критическая ошибка при получении статистики: {e}")
        import traceback
        traceback.print_exc()
        return None


def sync_avito_listings(db: Session, user_id: int, avito_account: AvitoAccount):
    """Синхронизировать объявления и статистику из Avito"""

    print("\n" + "="*60)
    print(f"НАЧИНАЮ СИНХРОНИЗАЦИЮ")
    print(f"Пользователь БД: {user_id}")
    print(f"Сохраненный токен: {avito_account.access_token[:50]}..." if avito_account.access_token else "НЕТ ТОКЕНА")
    print(f"Токен истекает: {avito_account.token_expires_at}")
    print(f"Текущее время: {datetime.now()}")
    print("="*60)

    # Проверить, не истёк ли токен
    if avito_account.token_expires_at and datetime.now() > avito_account.token_expires_at:
        print("⚠️  Токен истек, получаю новый...")
        token_data = get_access_token()
        if not token_data or "access_token" not in token_data:
            print("❌ Ошибка: не удалось получить новый токен")
            return False

        avito_account.access_token = token_data["access_token"]
        avito_account.token_expires_at = datetime.now() + timedelta(hours=24)
        db.commit()
        print("✅ Новый токен сохранен в БД")

    # Получить объявления из Avito
    print(f"\n📦 Запрашиваю объявления...")
    items = get_items_from_avito(avito_account.access_token, avito_account.avito_user_id)
    print(f"Получено объявлений: {len(items) if items else 0}")

    if not items:
        print("No items found in Avito")
        return False

    # Обновить/создать объявления в нашей БД
    listing_map = {}  # Маппирование avito_item_id -> listing объект
    for item in items:
        item_id = item.get("id")

        # Проверить, существует ли уже такое объявление
        listing = db.query(Listing).filter(
            Listing.user_id == user_id,
            Listing.avito_listing_id == str(item_id)
        ).first()

        if not listing:
            try:
                # Обработать поле category (может быть объект или строка)
                category = item.get("category", "")
                if isinstance(category, dict):
                    category = category.get("name", "")

                # Обработать поле location (может быть объект или строка)
                location = item.get("location", {})
                region = ""
                if isinstance(location, dict):
                    region = location.get("region", "")
                elif isinstance(location, str):
                    region = location

                # Создать новое объявление
                listing = Listing(
                    user_id=user_id,
                    avito_listing_id=str(item_id),
                    title=item.get("title", ""),
                    category=category,
                    price=item.get("price"),
                    status=item.get("status", "active"),
                    region=region
                )
                db.add(listing)
                db.flush()
                print(f"✅ Создано объявление: {item.get('title')} (ID: {item_id})")
            except Exception as e:
                print(f"❌ Ошибка при создании объявления ID {item_id}: {e}")
                print(f"   Данные: {item}")
                db.rollback()
                continue

        listing_map[item_id] = listing

    # Получить статистику ДЛЯ ВСЕХ объявлений в одном запросе
    print(f"\n📊 Запрашиваю статистику для {len(listing_map)} объявлений...")
    stats = get_item_stats(avito_account.access_token, user_id=avito_account.avito_user_id)

    if stats:
        print(f"  Статистика получена. Ключи: {list(stats.keys())}")
    else:
        print(f"  Статистика не получена (эндпоинт недоступен)")

    if stats and "result" in stats:
        print(f"\n" + "="*80)
        print("СОХРАНЕНИЕ СТАТИСТИКИ В БД")
        print("="*80)

        saved_count = 0
        skipped_count = 0
        error_count = 0

        items_list = stats["result"].get("items", [])
        print(f"Обрабатываю {len(items_list)} объявлений...")

        for item_stat in items_list:
            avito_item_id = item_stat.get("itemId")

            # Найти соответствующее объявление в нашей БД
            listing = listing_map.get(avito_item_id)
            if not listing:
                print(f"\n⚠️  Объявление ID {avito_item_id} не найдено в списке (может быть удалено)")
                continue

            stats_list = item_stat.get("stats", [])
            print(f"\n📝 Объявление ID {avito_item_id} (Listing ID {listing.id}):")
            print(f"   Записей статистики для обработки: {len(stats_list)}")

            for daily_stat in stats_list:
                try:
                    stat_date = datetime.fromisoformat(daily_stat["date"]).date()
                    uniq_views = daily_stat.get("uniqViews", 0)
                    uniq_contacts = daily_stat.get("uniqContacts", 0)
                    uniq_favorites = daily_stat.get("uniqFavorites", 0)

                    # Проверить, существует ли уже такая статистика
                    existing_stat = db.query(DailyStat).filter(
                        DailyStat.listing_id == listing.id,
                        DailyStat.date == stat_date
                    ).first()

                    if existing_stat:
                        skipped_count += 1
                        print(f"   ⊘ {stat_date}: уже существует (skip)")
                    else:
                        daily_stat_record = DailyStat(
                            listing_id=listing.id,
                            date=stat_date,
                            organic_views=0,
                            promoted_views=uniq_views,
                            total_views=uniq_views,
                            contacts_phone=0,
                            contacts_chat=uniq_contacts,
                            total_contacts=uniq_contacts,
                            favorites=uniq_favorites
                        )
                        db.add(daily_stat_record)
                        saved_count += 1
                        print(f"   ✓ {stat_date}: views={uniq_views}, contacts={uniq_contacts}, favorites={uniq_favorites}")

                except Exception as e:
                    error_count += 1
                    print(f"   ❌ {daily_stat.get('date')}: ОШИБКА - {e}")
                    continue

        print(f"\n" + "="*80)
        print(f"ИТОГИ СОХРАНЕНИЯ:")
        print(f"  Добавлено новых записей: {saved_count}")
        print(f"  Пропущено (уже существуют): {skipped_count}")
        print(f"  Ошибок: {error_count}")
        print("="*80)

        if saved_count > 0:
            print(f"\nСохраняю все изменения в БД...")
            db.commit()
            print(f"✅ БД обновлена успешно")
        else:
            print(f"\n⚠️  Нет новых записей для сохранения")
    else:
        print(f"  ⚠️  Статистика в ответе отсутствует или неверный формат")

    # Обновить время последней синхронизации
    avito_account.last_sync = datetime.now()
    avito_account.is_connected = True
    db.commit()

    print(f"Successfully synced {len(listing_map)} items from Avito")
    return True


def save_avito_token(db: Session, user_id: int, avito_user_id: str = None) -> bool:
    """Получить и сохранить токен Avito

    Args:
        db: Database session
        user_id: ID пользователя в нашей БД
        avito_user_id: ID аккаунта Avito (если известен)
    """
    try:
        print("\n" + "="*60)
        print("ПОДКЛЮЧЕНИЕ К AVITO")
        print(f"Пользователь БД: {user_id}")
        print(f"Avito Account ID: {avito_user_id}")
        print("="*60)

        token_data = get_access_token()
        if not token_data or "access_token" not in token_data:
            print("❌ Ошибка: не получил access_token из ответа")
            print(f"Ответ: {token_data}")
            return False

        access_token = token_data["access_token"]
        print(f"✅ Токен получен: {access_token[:50]}...")

        # Сохранить в БД
        avito_account = db.query(AvitoAccount).filter(
            AvitoAccount.user_id == user_id
        ).first()

        if not avito_account:
            print(f"📝 Создаю новую запись AvitoAccount для user_id={user_id}")
            avito_account = AvitoAccount(user_id=user_id)
        else:
            print(f"📝 Обновляю существующую запись AvitoAccount")

        avito_account.access_token = access_token
        avito_account.avito_user_id = avito_user_id or "personal"
        avito_account.token_expires_at = datetime.now() + timedelta(hours=24)
        avito_account.is_connected = True

        db.add(avito_account)
        db.commit()

        print(f"✅ Токен сохранен в БД успешно")
        print(f"Avito User ID: {avito_account.avito_user_id}")
        print(f"Истекает: {avito_account.token_expires_at}")
        return True

    except Exception as e:
        print(f"❌ Ошибка при сохранении токена: {e}")
        import traceback
        traceback.print_exc()
        return False


def verify_avito_credentials(access_token: str, user_id: str) -> bool:
    """Проверить, что user_id работает с полученным токеном

    Args:
        access_token: Access token для Avito API
        user_id: User ID аккаунта Avito

    Returns:
        True если credentials работают, False иначе
    """
    try:
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=1)
        payload = {"dateFrom": start_date.isoformat(), "dateTo": end_date.isoformat()}

        url = f"{AVITO_STATS_URL}/{user_id}/items"
        print(f"  Проверяю user_id {user_id}...")

        response = requests.post(
            url,
            headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
            json=payload,
            timeout=5
        )

        if response.status_code == 200:
            print(f"  ✅ User ID {user_id} работает!")
            return True
        elif response.status_code == 403:
            print(f"  ❌ User ID {user_id} недействителен (403 Forbidden)")
            return False
        else:
            print(f"  ⚠️ Неожиданный статус {response.status_code}")
            return False

    except Exception as e:
        print(f"  ❌ Ошибка при проверке: {e}")
        return False


def save_avito_token_with_keys(
    db: Session,
    user_id: int,
    client_id: str,
    client_secret: str,
    avito_user_id: str = None
) -> dict:
    """Получить и сохранить токен Avito используя переданные ключи

    Args:
        db: Database session
        user_id: ID пользователя в нашей БД
        client_id: Client ID из Avito API
        client_secret: Client Secret из Avito API
        avito_user_id: ID аккаунта Avito (должен быть указан)

    Returns:
        dict: {"success": bool, "message": str, "avito_user_id": str (if success)}
    """
    try:
        print("\n" + "="*60)
        print("ПОДКЛЮЧЕНИЕ К AVITO (С ПЕРЕДАННЫМИ КЛЮЧАМИ)")
        print(f"Пользователь БД: {user_id}")
        print(f"Client ID: {client_id[:20]}...")
        print(f"Avito User ID: {avito_user_id}")
        print("="*60)

        if not avito_user_id or avito_user_id.strip() == "":
            error_msg = "Ошибка: необходимо указать Avito User ID"
            print(f"❌ {error_msg}")
            return {"success": False, "message": error_msg}

        token_data = get_access_token(client_id, client_secret)
        if not token_data or "access_token" not in token_data:
            error_msg = "Не удалось получить токен от Avito. Проверьте Client ID и Secret."
            print(f"❌ {error_msg}")
            return {"success": False, "message": error_msg}

        access_token = token_data["access_token"]
        print(f"✅ Токен получен: {access_token[:50]}...")

        # Проверить, что user_id работает
        print(f"\n🔐 Проверяю учетные данные...")
        if not verify_avito_credentials(access_token, avito_user_id):
            error_msg = f"Avito User ID {avito_user_id} недействителен. Проверьте правильность ID."
            print(f"❌ {error_msg}")
            return {"success": False, "message": error_msg}

        # Сохранить в БД
        avito_account = db.query(AvitoAccount).filter(
            AvitoAccount.user_id == user_id
        ).first()

        if not avito_account:
            print(f"📝 Создаю новую запись AvitoAccount для user_id={user_id}")
            avito_account = AvitoAccount(user_id=user_id)
        else:
            print(f"📝 Обновляю существующую запись AvitoAccount")

        avito_account.access_token = access_token
        avito_account.avito_user_id = avito_user_id
        avito_account.token_expires_at = datetime.now() + timedelta(hours=24)
        avito_account.is_connected = True

        db.add(avito_account)
        db.commit()

        print(f"✅ Аккаунт Avito успешно подключен")
        print(f"Avito User ID: {avito_account.avito_user_id}")
        print(f"Истекает: {avito_account.token_expires_at}")

        return {
            "success": True,
            "message": "Аккаунт Avito успешно подключен",
            "avito_user_id": avito_user_id
        }

    except Exception as e:
        error_msg = f"Ошибка при подключении аккаунта: {str(e)}"
        print(f"❌ {error_msg}")
        import traceback
        traceback.print_exc()
        return {"success": False, "message": error_msg}
