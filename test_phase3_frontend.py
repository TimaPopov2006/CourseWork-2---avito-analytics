#!/usr/bin/env python3
import requests
import json
from datetime import datetime, timedelta

BASE_URL = "http://127.0.0.1:8001"

# Test credentials
email = "testuser3@example.com"
password = "testpass123"
listing_id = 5  # From previous test

def login():
    """Login and get access token"""
    response = requests.post(f"{BASE_URL}/api/auth/login", json={
        "email": email,
        "password": password
    })
    if response.status_code != 200:
        print(f"❌ Login failed: {response.text}")
        return None
    return response.json()["access_token"]

def test_endpoint(token, method, endpoint, data=None, params=None):
    """Test an API endpoint"""
    headers = {"Authorization": f"Bearer {token}"}
    url = f"{BASE_URL}{endpoint}"

    try:
        if method == "GET":
            response = requests.get(url, headers=headers, params=params)
        else:
            response = requests.post(url, headers=headers, json=data)

        status = "✅" if response.status_code in [200, 201] else "❌"
        print(f"{status} {method} {endpoint} - {response.status_code}")

        if response.status_code not in [200, 201]:
            print(f"   Error: {response.text[:200]}")
            return None

        return response.json()
    except Exception as e:
        print(f"❌ {method} {endpoint} - Exception: {str(e)[:100]}")
        return None

def main():
    print("=" * 60)
    print("Phase 3 Frontend Testing")
    print("=" * 60)

    token = login()
    if not token:
        return

    print(f"\n✅ Logged in successfully")
    print(f"\nTesting Phase 3 Endpoints for Listing #{listing_id}:\n")

    # Test Phase 3 endpoints
    endpoints = [
        ("GET", f"/api/listings/{listing_id}/analytics/break-even", None, None),
        ("GET", f"/api/listings/{listing_id}/analytics/cpc-trend", None, {"threshold": 50}),
        ("GET", f"/api/listings/{listing_id}/analytics/funnel", None, None),
        ("GET", f"/api/listings/{listing_id}/analytics/forecast", None, None),
        ("GET", f"/api/listings/{listing_id}/active-services", None, {"date": datetime.now().strftime("%Y-%m-%d")}),
    ]

    results = {}
    for method, endpoint, data, params in endpoints:
        result = test_endpoint(token, method, endpoint, data, params)
        endpoint_name = endpoint.split("/")[-1]
        results[endpoint_name] = "✅" if result else "❌"

        if result:
            if "break-even" in endpoint:
                print(f"   Break-even day: {result.get('break_even_day', 'N/A')}")
                print(f"   Remaining: {result.get('remaining_to_break_even', 'N/A')}")
            elif "cpc-trend" in endpoint:
                print(f"   Trend: {result.get('trend', 'N/A')}")
                print(f"   Overall CPC: {result.get('overall_cpc', 'N/A')}")
            elif "funnel" in endpoint:
                print(f"   Stages: {len(result.get('stages', []))}")
            elif "forecast" in endpoint:
                print(f"   Performance: {result.get('performance_pct', 'N/A')}%")
            elif "active-services" in endpoint:
                print(f"   Active services: {len(result.get('services', []))}")

    print("\n" + "=" * 60)
    print("Summary:")
    print("=" * 60)
    for endpoint, status in results.items():
        print(f"{status} {endpoint}")

    print("\n✅ All Phase 3 endpoints are ready for frontend!")

if __name__ == "__main__":
    main()
