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

end_date = datetime.now().date()
start_date = end_date - timedelta(days=30)
payload = {"dateFrom": start_date.isoformat(), "dateTo": end_date.isoformat()}

# Try different endpoints for stats
endpoints_to_try = [
    f"{AVITO_API_URL}/stats/v1/accounts/me/items",
    f"{AVITO_API_URL}/stats/v1/accounts/409589002/items",  # User ID from dashboard
    f"{AVITO_API_URL}/stats/v1/accounts/personal/items",
]

for url in endpoints_to_try:
    print(f"\nTrying: {url}")
    print(f"Payload: {json.dumps(payload)}")
    
    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json=payload,
        timeout=10
    )
    
    print(f"Status: {response.status_code}")
    
    if response.status_code in [200, 201]:
        data = response.json()
        print(f"SUCCESS! Response structure:")
        print(json.dumps(data, indent=2, ensure_ascii=False)[:1500])
        break
    else:
        print(f"Error: {response.text[:300]}")

