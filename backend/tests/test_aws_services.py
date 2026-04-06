import os
import sys
from pathlib import Path
from dotenv import load_dotenv

import boto3
from botocore.exceptions import ClientError, BotoCoreError

# Ensure src/ is in the path to import config
current_dir = Path(__file__).parent.parent
sys.path.insert(0, str(current_dir / "src"))

from tools.config import (
    EMPLOYEE_TABLE_NAME,
    VISITOR_LOG_TABLE_NAME,
    COMPANY_INFO_S3_BUCKET,
    COMPANY_INFO_S3_KEY,
    FACE_S3_BUCKET,
    FACE_IMAGE_BUCKET,
    AWS_REGION
)

def format_status(success: bool) -> str:
    return "✅ Working" if success else "❌ Failed"

def test_dynamodb_table(dynamodb, table_name: str) -> tuple[bool, str]:
    if not table_name:
        return False, "Not configured in environment variables."
        
    try:
        table = dynamodb.Table(table_name)
        # Attempt to load the table properties to see if it exists
        status = table.table_status
        return True, f"Status: {status}, ItemCount: {table.item_count}"
    except ClientError as e:
        return False, f"AWS Error: {e.response['Error']['Message']}"
    except Exception as e:
        return False, f"Unexpected error: {str(e)}"

def test_s3_bucket(s3, bucket_name: str, check_key: str = None) -> tuple[bool, str]:
    if not bucket_name:
        return False, "Not configured in environment variables."
        
    try:
        # Check bucket
        s3.head_bucket(Bucket=bucket_name)
        
        # Check specific key if provided
        if check_key:
            try:
                s3.head_object(Bucket=bucket_name, Key=check_key)
                return True, f"Bucket accessible. Found specified key: {check_key}"
            except ClientError as e:
                # 404 is Not Found, 403 is Forbidden
                return True, f"Bucket accessible, but key '{check_key}' not found or accessible."
        
        return True, "Bucket accessible."
    except ClientError as e:
        return False, f"AWS Error: {e.response.get('Error', {}).get('Message', str(e))}"
    except Exception as e:
        return False, f"Unexpected error: {str(e)}"

def run_tests():
    print(f"\n🚀 Running AWS Data Services Test Cases for Region {AWS_REGION}...\n" + "="*60)
    
    try:
        dynamodb = boto3.resource('dynamodb', region_name=AWS_REGION)
        s3 = boto3.client('s3', region_name=AWS_REGION)
    except Exception as e:
        print(f"❌ Failed to initialize Boto3 clients. Ensure AWS credentials are correct.\n{e}")
        return

    # 1. Test Employee Database
    print("\n📦 1. Testing Employee Database (DynamoDB)")
    emp_success, emp_msg = test_dynamodb_table(dynamodb, EMPLOYEE_TABLE_NAME)
    print(f"[{format_status(emp_success)}] Table '{EMPLOYEE_TABLE_NAME}'")
    print(f"Details: {emp_msg}")

    # 2. Test Visitor Log Database
    print("\n📦 2. Testing Visitor Log Database (DynamoDB)")
    vis_success, vis_msg = test_dynamodb_table(dynamodb, VISITOR_LOG_TABLE_NAME)
    print(f"[{format_status(vis_success)}] Table '{VISITOR_LOG_TABLE_NAME}'")
    print(f"Details: {vis_msg}")

    # 3. Test Company Info Storage
    print("\n📂 3. Testing Company Info Storage (S3)")
    cmp_success, cmp_msg = test_s3_bucket(s3, COMPANY_INFO_S3_BUCKET, COMPANY_INFO_S3_KEY)
    print(f"[{format_status(cmp_success)}] Bucket '{COMPANY_INFO_S3_BUCKET}'")
    print(f"Details: {cmp_msg}")

    # 4. Test Employee Face Imagery Storage
    print("\n📂 4. Testing Employee Face Images Storage (S3)")
    face_success, face_msg = test_s3_bucket(s3, FACE_S3_BUCKET)
    print(f"[{format_status(face_success)}] Bucket '{FACE_S3_BUCKET}'")
    print(f"Details: {face_msg}")
    
    print("\n" + "="*60 + "\n✅ Test Sequence Completed.\n")

if __name__ == "__main__":
    run_tests()
