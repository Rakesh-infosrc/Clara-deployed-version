import sys
import os
from pathlib import Path

# Fix encoding issues for printing to file in Windows
sys.stdout.reconfigure(encoding='utf-8')

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from flow_manager import VirtualReceptionistFlow
from agent_state import set_preferred_language

def test():
    fm = VirtualReceptionistFlow()
    set_preferred_language("en")
    
    success, msg, next_state = fm.process_user_classification("employee")
    print(f"Input='employee' => Success={success}, State={next_state}")
    
    success, msg, next_state = fm.process_user_classification("english")
    print(f"Input='english' => Success={success}, State={next_state}")

if __name__ == "__main__":
    test()
