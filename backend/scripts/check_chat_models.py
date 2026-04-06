import os
import ast

filepath = r"venv_new\Lib\site-packages\livekit\plugins\google\models.py"
with open(filepath, "r", encoding="utf-8") as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    if "ChatModels =" in line:
        print("".join(lines[i:i+15]))
        break
