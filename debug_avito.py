#!/usr/bin/env python3
import requests
import json
from datetime import datetime, timedelta

AVITO_API_URL = "https://api.avito.ru"
CLIENT_ID = "KVkw--ps6O-PDWQUBvIm"
CLIENT_SECRET = "LhqjpmthozHaCZDQr8-YwIGSdDw16ljWhUsvp7XU"

# Get token
print("Getting token...")
response = requests.post(
    f"{AVITO_API_URL}/token/",
    data={"grant_type": "client_credentials", "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET},
    headers={"Content-Type": "application/x-www-form-urlencoded"}
)
token = response.json().get("access_token")
print(f"Token: {token[:30]}...\n")

# Get items - full structure
print("Getting items - full structure:")
response = requests.get(
    f"{AVITO_API_URL}/core/v1/items",
    headers={"Authorization": f"Bearer {token}"},
    params={"per_page": 5}
)
items_data = response.json()
print(json.dumps(items_data, indent=2, ensure_ascii=False)[:2000])

# Check if we need to use account endpoints
print("\n\nTrying /core/v1/accounts/me endpoint:")
response = requests.get(
    f"{AVITO_API_URL}/core/v1/accounts/me",
    headers={"Authorization": f"Bearer {token}"}
)
print(f"Status: {response.status_code}")
if response.status_code == 200:
    print(json.dumps(response.json(), indent=2, ensure_ascii=False)[:1000])
else:
    print(f"Error: {response.text[:500]}")
