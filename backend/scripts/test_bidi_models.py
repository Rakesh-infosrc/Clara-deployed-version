import os
import asyncio
from google import genai
from google.genai import types
from dotenv import load_dotenv

load_dotenv()

async def test_live():
    client = genai.Client()
    
    # List all models
    models = client.models.list()
    for m in models:
        if "gemini-2" in m.name:
            print(f"MODEL: {m.name} Methods: {getattr(m, 'supported_generation_methods', [])}")

asyncio.run(test_live())
