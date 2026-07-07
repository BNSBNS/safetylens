"""One-off maintenance utility: bulk-delete Roboflow vision-AI events.

Reads credentials from .env — never hardcode the API key here.
Workflow: list use cases (1) → collect event ids (2) → paste into step 3 and run.
"""
import os

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.environ["ROBOFLOW_API_KEY"]
USE_CASE_ID = os.environ.get("VISION_USE_CASE_ID", "")

# 1) list use cases (find the use-case id)
# response = requests.get(
#     "https://api.roboflow.com/vision-events/use-cases",
#     headers={"Authorization": f"Bearer {API_KEY}"},
# )
# print(response.json())

# 2) list all vision AI event ids for the use case
# import roboflow
# rf = roboflow.Roboflow(api_key=API_KEY)
# ws = rf.workspace()
# all_event_ids = [
#     evt["eventId"]
#     for page in ws.query_all_vision_events(USE_CASE_ID)
#     for evt in page
# ]
# print(all_event_ids)

# 3) drop them
all_event_ids = [
    # paste event ids from step 2 here
]

batch_size = 1000
for i in range(0, len(all_event_ids), batch_size):
    batch = all_event_ids[i:i + batch_size]

    response = requests.post(
        "https://api.roboflow.com/vision-events/delete",
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        json={"useCaseId": USE_CASE_ID, "eventIds": batch},
    )
    print(response.json())
