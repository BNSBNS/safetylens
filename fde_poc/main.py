"""SafetyLens FDE POC — webcam → Roboflow Workflow → display.

Uses InferenceHTTPClient to send frames to either a local Docker
inference server or the Roboflow serverless API — just change the URL.

"""
import os
import sys
import time

import cv2
from dotenv import load_dotenv
from inference_sdk import InferenceHTTPClient

from sink import display, on_prediction, extract_compliance, extract_predictions

load_dotenv()

CAMERA = os.getenv("CAMERA", "0")
ZONE_NAME = os.getenv("ZONE_NAME", "default")
MAX_FPS = float(os.getenv("MAX_FPS", "15"))
# SERVER_URL = os.getenv("ROBOFLOW_API_URL")
SERVER_URL = os.getenv("ROBOFLOW_API_URL_LOCAL")
ZONE_RISK_LEVEL = os.getenv("ZONE_RISK_LEVEL")
CONFIDENCE_THRESHOLD = float(os.getenv("CONFIDENCE_THRESHOLD", "0.5"))

client = InferenceHTTPClient(
    api_url=SERVER_URL,
    api_key=os.environ["ROBOFLOW_API_KEY"],
)

WORKSPACE = os.environ["ROBOFLOW_WORKSPACE"]
WORKFLOW_ID = os.environ["ROBOFLOW_WORKFLOW_ID"]


def main():
    source = int(CAMERA) if CAMERA.isdigit() else CAMERA
    min_interval = 1.0 / MAX_FPS

    print("SafetyLens FDE POC")
    print(f"  Server    : {SERVER_URL}")
    print(f"  Workspace : {WORKSPACE}")
    print(f"  Workflow  : {WORKFLOW_ID}")
    print(f"  Zone      : {ZONE_NAME}")
    print(f"  Max FPS   : {MAX_FPS}")
    print(f"  Camera    : {CAMERA}")
    print()

    cap = cv2.VideoCapture(source)
    if not cap.isOpened():
        print(f"ERROR: cannot open camera source: {source}")
        sys.exit(1)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    print(f"  Capture   : {int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}")
    print("Running... first frame may take 30-60s while model loads.\n", flush=True)

    try:
        while True:
            t0 = time.monotonic()
            ret, frame = cap.read()
            if not ret:
                break

            results = client.run_workflow(
                workspace_name=WORKSPACE,
                workflow_id=WORKFLOW_ID,
                images={"image": frame},
                parameters={
                    "zone_name": ZONE_NAME,
                    "zone_risk_level": ZONE_RISK_LEVEL,
                    "confidence_threshold": CONFIDENCE_THRESHOLD,
                },
                use_cache=True,
            )
            # print(f'raw results: {results}')
            result = results[0] if results else {}
            # print(f'extracted result: {result}')

            preds = extract_predictions(result)
            comp = extract_compliance(result)
            display(result.get("output_image"), frame)
            on_prediction(comp, preds)

            elapsed = time.monotonic() - t0
            if elapsed < min_interval:
                time.sleep(min_interval - elapsed)
    except KeyboardInterrupt:
        print("Stopping...")
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
