import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
genai.configure(api_key=api_key)
for m in genai.list_models():
    if "flash" in m.name:
        print(m.name, m.supported_generation_methods)
