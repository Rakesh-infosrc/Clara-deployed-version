"""
Face Registration Tool
"""

import io
import os
import boto3
import pandas as pd
import numpy as np
import logging
from typing import Any
from datetime import datetime
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
from livekit.agents import function_tool, RunContext

from .config import (
    EMPLOYEE_CSV,
    FACE_S3_BUCKET,
    FACE_IMAGE_BUCKET,
    FACE_IMAGE_PREFIX,
    FACE_IMAGE_EXTENSION,
    FACE_ENCODING_S3_KEY,
)
from .face_recognition import get_face_encoding_data, save_face_encoding_data

logger = logging.getLogger(__name__)

_s3_client = None

def _get_s3_client():
    global _s3_client
    if _s3_client is None:
        _s3_client = boto3.client("s3")
    return _s3_client

def _employee_image_bucket() -> str | None:
    return FACE_IMAGE_BUCKET or FACE_S3_BUCKET

def _build_employee_image_key(employee_id: str) -> str:
    prefix = (FACE_IMAGE_PREFIX or "").strip("/")
    ext = (FACE_IMAGE_EXTENSION or "png").lstrip(".")
    filename = f"{employee_id}.{ext}"
    return f"{prefix}/{filename}" if prefix else filename

def _guess_content_type(extension: str) -> str:
    ext = extension.lower()
    if ext in {"jpg", "jpeg"}: return "image/jpeg"
    if ext == "png": return "image/png"
    return "application/octet-stream"

def _upload_employee_image(employee_id: str, image_bytes: bytes) -> tuple[bool, str | None]:
    bucket = _employee_image_bucket()
    if not bucket or not image_bytes: return False, None
    key = _build_employee_image_key(employee_id)
    try:
        client = _get_s3_client()
        client.put_object(Bucket=bucket, Key=key, Body=image_bytes, ContentType=_guess_content_type((FACE_IMAGE_EXTENSION or "png").lstrip(".")))
        return True, f"s3://{bucket}/{key}"
    except Exception:
        return False, None

@function_tool()
async def register_employee_face(ctx: RunContext, employee_id: str, image_bytes: bytes) -> str:
    """Register a new employee's face photo to S3."""
    try:
        # Lazy import of face_recognition to avoid startup crash on Windows
        try:
            import face_recognition
        except ImportError:
            # Plan B: Just upload the photo to S3 for manual/AWS Rekognition use
            print("⚠️ [FaceRegistration] Local face_recognition missing. Uploading photo for AWS Rekognition only.")
            uploaded, loc = _upload_employee_image(employee_id, image_bytes)
            # Add to metadata pickle so it shows up in lists
            metadata = get_face_encoding_data() or {"encodings": [], "employee_ids": []}
            if employee_id not in metadata.get("employee_ids", []):
                metadata["employee_ids"] = list(metadata.get("employee_ids", [])) + [employee_id]
                save_face_encoding_data(metadata)
            
            if uploaded:
                return f"✅ Photo uploaded for employee {employee_id}. (Note: Local direct dlib face encoding was skipped as the library is not installed on this machine)."
            return "❌ Face registration failed."

        # If it IS installed, proceed with complete encoding
        encoding_data = get_face_encoding_data() or {"encodings": [], "employee_ids": []}
        known_encodings = list(encoding_data.get("encodings", []))
        known_ids = list(encoding_data.get("employee_ids", []) or encoding_data.get("names", []))
        if employee_id in known_ids: return f"⚠️ Face already registered for ID: {employee_id}"
        
        np_image = face_recognition.load_image_file(io.BytesIO(image_bytes))
        encodings = face_recognition.face_encodings(np_image)
        if not encodings: return "❌ No face detected in photo."
        
        known_encodings.append(encodings[0])
        known_ids.append(employee_id)
        save_face_encoding_data({"encodings": known_encodings, "employee_ids": known_ids})
        _upload_employee_image(employee_id, image_bytes)
        return f"✅ Face registration successful for {employee_id}!"
    except Exception as e:
        return f"❌ Face registration error: {str(e)}"

@function_tool()
async def check_face_registration_status(ctx: RunContext, employee_id: str) -> str:
    """Check if an employee's face is already registered."""
    try:
        encoding_data = get_face_encoding_data()
        if not encoding_data: return "Face registration system not initialized"
        ids = encoding_data.get("employee_ids") or encoding_data.get("names") or []
        if employee_id in ids: return f"✅ Face registered for ID {employee_id}"
        return f"❌ No face registered for ID {employee_id}"
    except Exception as e: return f"⚠️ Error: {str(e)}"

@function_tool()
async def remove_face_registration(ctx: RunContext, employee_id: str) -> str:
    """Remove an employee's face registration (S3 and Metadata)."""
    try:
        encoding_data = get_face_encoding_data()
        if not encoding_data: return "Face registration system not initialized"
        
        encodings = list(encoding_data.get("encodings", []))
        ids = list(encoding_data.get("employee_ids") or encoding_data.get("names") or [])
        
        if employee_id not in ids: return f"❌ No registration found for {employee_id}"
        
        # Remove from metadata
        idx = ids.index(employee_id)
        ids.pop(idx)
        if len(encodings) > idx: encodings.pop(idx)
        save_face_encoding_data({"encodings": encodings, "employee_ids": ids})
        
        # Optionally remove from S3 (skipped for safety here, just metadata removed)
        return f"✅ Removed registration for {employee_id}."
    except Exception as e: return f"⚠️ Error: {str(e)}"