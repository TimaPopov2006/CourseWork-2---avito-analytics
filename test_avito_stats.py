import requests
import json
from datetime import datetime, timedelta

AVITO_API_URL = 'https://api.avito.ru'
CLIENT_ID = 'KVkw--ps6O-PDWQUBvIm'
CLIENT_SECRET = 'LhqjpmthozHaCZDQr8-YwIGSdDw16ljWhUsvp7XU'

print("=" * 70)
print("ПОЛУЧЕНИЕ ТОКЕНА")
print("=" * 70)

token_response = requests.post(
    f'{AVITO_API_URL}/token/',
    data={
        'grant_type': 'client_credentials',
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET
    },
    headers={'Content-Type': 'application/x-www-form-urlencoded'}
)

if token_response.status_code != 200:
    print(f'ОШИБКА: Не удалось получить токен (статус {token_response.status_code})')
    exit(1)

access_token = token_response.json().get('access_token')
print(f'Токен получен: {access_token[:50]}...')
print()

# Сначала получим список объявлений
print("=" * 70)
print("ПОЛУЧЕНИЕ СПИСКА ОБЪЯВЛЕНИЙ")
print("=" * 70)

response = requests.get(
    f'{AVITO_API_URL}/core/v1/items',
    headers={
        'Authorization': f'Bearer {access_token}',
        'Content-Type': 'application/json'
    },
    params={'per_page': 10, 'page': 1, 'status': 'active'}
)

if response.status_code != 200:
    print(f'ОШИБКА: Не удалось получить объявления (статус {response.status_code})')
    exit(1)

data = response.json()
items = data.get('resources', data.get('items', []))
print(f'Получено объявлений: {len(items)}')

if len(items) == 0:
    print('Нет объявлений для тестирования статистики')
    # Тестируем с фиксированным ID
    test_item_id = 123456789
    print(f'\nТестирую статистику с фиксированным ID: {test_item_id}')
else:
    test_item_id = items[0].get('id')
    print(f'Тестирую статистику для объявления ID: {test_item_id}')

print()

# Теперь попробуем получить статистику
print("=" * 70)
print("ТЕСТИРОВАНИЕ СТАТИСТИКИ")
print("=" * 70)

end_date = datetime.now().date()
start_date = end_date - timedelta(days=7)

stat_endpoints = [
    ('/stats/v1/accounts/me/items', 'POST'),
    ('/stats/v1/accounts/{user_id}/items', 'POST'),
    ('/core/v1/stats/items', 'POST'),
    ('/stats/v1/items', 'POST'),
]

for endpoint, method in stat_endpoints:
    url = f'{AVITO_API_URL}{endpoint}'
    print(f'\nТестирую: {endpoint} ({method})')

    payload = {
        'itemIds': [test_item_id],
        'dateFrom': start_date.isoformat(),
        'dateTo': end_date.isoformat(),
        'metrics': ['uniqViews', 'uniqContacts', 'uniqFavorites'],
        'grouping': 'day'
    }

    try:
        if method == 'POST':
            response = requests.post(
                url,
                headers={
                    'Authorization': f'Bearer {access_token}',
                    'Content-Type': 'application/json'
                },
                json=payload,
                timeout=5
            )
        else:
            response = requests.get(
                url,
                headers={'Authorization': f'Bearer {access_token}'},
                timeout=5
            )

        print(f'  Статус: {response.status_code}')

        if response.status_code in [200, 201]:
            print(f'  УСПЕХ! Ответ:')
            try:
                data = response.json()
                print(f'  {json.dumps(data, indent=2, ensure_ascii=False)[:500]}')
            except:
                print(f'  {response.text[:200]}')
        elif response.status_code == 404:
            print(f'  404 - не найден')
        else:
            print(f'  Ответ: {response.text[:200]}')

    except Exception as e:
        print(f'  Ошибка: {e}')
