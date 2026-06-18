import json
import requests
import os
from dotenv import load_dotenv

load_dotenv()
GRAPH_URL = f"https://graph.facebook.com/v21.0"

with open("token.json", "r") as f:
    token_data = json.load(f)
    token = token_data["access_token"]

# Need ig_id
r = requests.get(f"{GRAPH_URL}/me/accounts", params={"access_token": token, "fields": "id,name,instagram_business_account"})
ig_id = r.json()["data"][0]["instagram_business_account"]["id"]

for tf in ["this_month", "this_week", "last_28_days", "last_7_days", "today"]:
    print(f"Testing timeframe={tf} ...")
    res = requests.get(f"{GRAPH_URL}/{ig_id}/insights", params={
        "metric": "reached_audience_demographics",
        "period": "lifetime",
        "timeframe": tf,
        "breakdown": "city",
        "metric_type": "total_value",
        "access_token": token,
    })
    if res.status_code == 200:
        print("SUCCESS!")
        break
    else:
        print("FAILED:", res.json())
