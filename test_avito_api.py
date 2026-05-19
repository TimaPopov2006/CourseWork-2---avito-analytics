#!/usr/bin/env python3
import requests
import json
from datetime import datetime, timedelta

AVITO_API_URL = "https://api.avito.ru"
AVITO_TOKEN_URL = f"{AVITO_API_URL}/token/"
AVITO_STATS_URL = f"{AVITO_API_URL}/stats/v1/accounts"

CLIENT_ID = "KVkw--ps6O-PDWQUBvIm"
CLIENT_SECRET = "LhqjpmthozHaCZDQr8-YwIGSdDw16ljWhUsvp7XU"

def test_token():
    print("\n" + "="*60)
    print("[1] TEST: Getting token")
    print("="*60)

    try:
        response = requests.post(
            AVITO_TOKEN_URL,
            data={
                "grant_type": "client_credentials",
                "client_id": CLIENT_ID,
                "client_secret": CLIENT_SECRET
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=5
        )

        print(f"URL: {AVITO_TOKEN_URL}")
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:300]}")

        if response.status_code == 200:
            data = response.json()
            token = data.get("access_token")
            if token:
                print(f"[OK] Token received: {token[:50]}...")
                return token
        print(f"[ERROR] Failed to get token: {response.status_code}")
        return None
    except Exception as e:
        print(f"[ERROR] Exception: {e}")
        return None


def test_items(token):
    print("\n" + "="*60)
    print("[2] TEST: Getting items")
    print("="*60)

    if not token:
        print("[ERROR] No token")
        return None, []

    try:
        url = f"{AVITO_API_URL}/core/v1/items"
        response = requests.get(
            url,
            headers={"Authorization": f"Bearer {token}"},
            params={"per_page": 10, "page": 1, "status": "active"},
            timeout=5
        )

        print(f"URL: {url}")
        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:300]}")

        if response.status_code == 200:
            data = response.json()
            resources = data.get("resources", [])
            print(f"[OK] Got {len(resources)} items")

            if resources:
                first_item = resources[0]
                user_id = first_item.get("userId")
                print(f"First item ID: {first_item.get('id')}")
                print(f"User ID: {user_id}")
                return user_id, resources
            print("[WARNING] No items found")
            return None, []
        else:
            print(f"[ERROR] HTTP {response.status_code}")
            return None, []
    except Exception as e:
        print(f"[ERROR] Exception: {e}")
        return None, []


def test_stats(token, user_id):
    print("\n" + "="*60)
    print("[3] TEST: Getting stats")
    print("="*60)

    if not token or not user_id:
        print("[ERROR] No token or user_id")
        return None

    try:
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=30)

        url = f"{AVITO_STATS_URL}/{user_id}/items"
        payload = {
            "dateFrom": start_date.isoformat(),
            "dateTo": end_date.isoformat()
        }

        print(f"URL: {url}")
        print(f"User ID: {user_id}")
        print(f"Period: {start_date} to {end_date}")
        print(f"Payload: {json.dumps(payload)}")

        response = requests.post(
            url,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=payload,
            timeout=10
        )

        print(f"Status: {response.status_code}")
        print(f"Response: {response.text[:1000]}")

        if response.status_code in [200, 201]:
            data = response.json()
            print(f"[OK] Stats received!")
            print(f"Keys: {list(data.keys())}")

            if "result" in data and "items" in data.get("result", {}):
                items = data["result"]["items"]
                print(f"Items in response: {len(items)}")
                for idx, item in enumerate(items[:3]):
                    print(f"  Item {idx+1}: ID={item.get('itemId')}, stats={len(item.get('stats', []))}")

            return data
        else:
            print(f"[ERROR] HTTP {response.status_code}")
            return None
    except Exception as e:
        print(f"[ERROR] Exception: {e}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    print("\n" + "="*60)
    print("AVITO API TEST")
    print("="*60)

    token = test_token()
    user_id, items = test_items(token)

    if user_id:
        stats = test_stats(token, user_id)
    else:
        print("\n[WARNING] Could not get user_id")

    print("\n" + "="*60)
    print("TEST COMPLETED")
    print("="*60)
