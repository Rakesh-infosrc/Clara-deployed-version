import io
import os
import boto3
import pickle
import logging
import concurrent.futures
from typing import Any
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
from livekit.agents import function_tool, RunContext

# Import local repositories
from .config import AWS_REGION, FACE_IMAGE_BUCKET, FACE_ENCODING_S3_KEY
from .employee_repository import get_employee_by_id

# Setup logger
logger = logging.getLogger(__name__)

_rekognition = None
_s3_client = None
_cached_metadata = None  # Local cache for faster ID->Name lookup

def _get_rekognition():
    global _rekognition
    if _rekognition is None:
        _rekognition = boto3.client("rekognition", region_name=AWS_REGION or "us-east-1")
    return _rekognition

def _get_s3_client():
    global _s3_client
    if _s3_client is None:
        _s3_client = boto3.client("s3", region_name=AWS_REGION or "us-east-1")
    return _s3_client

# --- Pickle Metadata Utilities (Required by Registration) ---

def get_face_encoding_data() -> dict | None:
    """Reads the metadata pickle file from S3 (Employee IDs, etc)"""
    try:
        s3 = _get_s3_client()
        bucket = FACE_IMAGE_BUCKET
        key = FACE_ENCODING_S3_KEY
        if not bucket or not key: return None
        
        response = s3.get_object(Bucket=bucket, Key=key)
        return pickle.loads(response["Body"].read())
    except Exception:
        return None

def save_face_encoding_data(data: dict) -> bool:
    """Saves updated metadata back to S3"""
    try:
        s3 = _get_s3_client()
        bucket = FACE_IMAGE_BUCKET
        key = FACE_ENCODING_S3_KEY
        if not bucket or not key: return False
        
        s3.put_object(Bucket=bucket, Key=key, Body=pickle.dumps(data))
        return True
    except Exception:
        return False

# --- Core Recognition Logic ---

def _get_employee_name(employee_id: str) -> str | None:
    try:
        record = get_employee_by_id(employee_id)
        return record.get("name") if record else None
    except Exception: return None

def _compare_single_face(rek, image_bytes, bucket, key, threshold):
    """Worker function for parallel AWS comparison"""
    try:
        result = rek.compare_faces(SourceImage={'Bytes': image_bytes}, TargetImage={'S3Object': {'Bucket': bucket, 'Name': key}}, SimilarityThreshold=threshold)
        matches = result.get("FaceMatches", [])
        return {"key": key, "similarity": matches[0]["Similarity"]} if matches else None
    except Exception: return None

def run_face_verify(image_bytes: bytes):
    """⚡ INSTANT Face Verification using Multi-threaded AWS Rekognition ⚡"""
    if not image_bytes: return {"status": "error", "message": "No image data"}

    rek = _get_rekognition()
    s3 = _get_s3_client()
    bucket = FACE_IMAGE_BUCKET
    threshold = 65.0 

    try:
        # List photos in parallel
        list_response = s3.list_objects_v2(Bucket=bucket, Prefix="Employee_Images/")
        objects = [o for o in list_response.get("Contents", []) if o["Key"].lower().endswith((".jpg", ".png"))]
        
        if not objects: return {"status": "not_recognized", "message": "DB Empty"}

        # Use ThreadPool for 1-second verification
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(_compare_single_face, rek, image_bytes, bucket, obj["Key"], threshold) for obj in objects]
            for future in concurrent.futures.as_completed(futures):
                match = future.result()
                if match:
                    employee_id = os.path.basename(os.path.splitext(match["key"])[0])
                    name = _get_employee_name(employee_id) or f"Employee {employee_id}"
                    return {"status": "success", "employeeId": employee_id, "name": name, "message": f"Welcome back, {name}!"}

        return {"status": "not_recognized", "message": "Face not recognized"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@function_tool
def face_verify(ctx: RunContext, image_bytes: bytes):
    return run_face_verify(image_bytes)

@function_tool
def face_login(ctx: RunContext, image_bytes: bytes) -> str:
    """Helper for Gemini tool use"""
    res = run_face_verify(image_bytes)
    return f"✅ Welcome {res['name']}" if res['status'] == 'success' else f"❌ {res['message']}"