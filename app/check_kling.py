
import os
import requests
from datetime import datetime, timedelta, timezone

API_KEY = os.getenv("KLING_API_KEY")

if not API_KEY:
    raise RuntimeError("KLING_API_KEY is missing.")

now = datetime.now(timezone.utc)
start = now - timedelta(days=30)

start_ms = int(start.timestamp() * 1000)
end_ms = int(now.timestamp() * 1000)

url = "https://api-singapore.klingai.com/account/costs"

headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

params = {
    "start_time": start_ms,
    "end_time": end_ms
}

print("Checking Kling API account...")
print("No video will be generated.")

response = requests.get(
    url,
    headers=headers,
    params=params,
    timeout=60
)

print("HTTP status:", response.status_code)

response.raise_for_status()

result = response.json()

if result.get("code") != 0:
    raise RuntimeError(
        "Kling response: " + str(result.get("message"))
    )

data = result.get("data", {})

packages = data.get(
    "resource_pack_subscribe_infos", []
)

if not packages:
    print("No API resource packages were returned.")

for package in packages:

    print("------------------------------")
    print("Package:", package.get("resource_pack_name"))
    print("Status:", package.get("status"))
    print("Total:", package.get("total_quantity"))
    print("Remaining:", package.get("remaining_quantity"))
    print("Applicable models:", package.get("resource_pack_applicable_models"))

print("------------------------------")
print("Account check completed.")
print("No video generation request was made.")
