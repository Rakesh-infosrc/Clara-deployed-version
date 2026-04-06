import os
import asyncio
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

async def test_live():
    client = genai.Client(http_options={'api_version': 'v1alpha'})
    
    models = ["gemini-2.0-flash", "gemini-2.0-flash-exp", "gemini-2.0-flash-live-001", "gemini-2.0-flash-alpha"]
    for m in models:
        try:
            async with client.aio.live.connect(model=m) as session:
                print(f"SUCCESS: {m}")
                break
        except Exception as e:
            print(f"FAILED {m}: {e}")

asyncio.run(test_live())
