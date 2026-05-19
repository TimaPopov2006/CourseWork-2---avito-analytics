#!/usr/bin/env python3
import requests
import json
from datetime import datetime, timedelta

AVITO_API_URL = "https://api.avito.ru"
CLIENT_ID = "KVkw--ps6O-PDWQUBvIm"
CLIENT_SECRET = "LhqjpmthozHaCZDQr8-YwIGSdDw16ljWhUsvp7XU"

# Get token
response = requests.post(
    f"{AVITO_API_URL}/token/",
    data={"grant_type": "client_credentials", "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET},
    headers={"Content-Type": "application/x-www-form-urlencoded"}
)
token = response.json().get("access_token")
print(f"Token: {token[:30]}...\n")

# Try to find user ID from items API response
print("Checking items response headers and metadata...")
response = requests.get(
    f"{AVITO_API_URL}/core/v1/items",
    headers={"Authorization": f"Bearer {token}"},
    params={"per_page": 1}
)

print("Response headers:", dict(response.headers))
data = response.json()
print("\nResponse JSON structure:")
print(json.dumps(data, indent=2, ensure_ascii=False)[:1000])

# Check if there's a way to get profile info
endpoints_to_try = [
    "/core/v1/accounts",
    "/core/v1/profile",
    "/core/v1/me",
    "/api/v1/profile",
]

print("\n\nTrying various account endpoints:")
for endpoint in endpoints_to_try:
    url = f"{AVITO_API_URL}{endpoint}"
    print(f"\nTrying: {url}")
    try:
        response = requests.get(url, headers={"Authorization": f"Bearer {token}"}, timeout=5)
        print(f"  Status: {response.status_code}")
        if response.status_code in [200, 201]:
            print(f"  Success! Data: {response.text[:300]}")
    except:
        pass

# The only working endpoint we found is /stats/v1/accounts/{id}/items
# So we need to determine the user_id from somewhere else
# Let's check if we can extract it from error messages or other endpoints

print("\n\nChecking stats endpoint with different IDs:")
end_date = datetime.now().date()
start_date = end_date - timedelta(days=1)
payload = {"dateFrom": start_date.isoformat(), "dateTo": end_date.isoformat()}

# Try to extract from error message or find pattern
response = requests.post(
    f"{AVITO_API_URL}/stats/v1/accounts/12345/items",
    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    json=payload,
    timeout=5
)
print(f"Wrong ID (12345) Status: {response.status_code}")
print(f"Response: {response.text[:300]}")
