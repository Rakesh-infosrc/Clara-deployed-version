import os
import time
import logging
from dotenv import load_dotenv
from livekit.agents import WorkerOptions, cli, JobContext, AutoSubscribe, function_tool
from livekit.agents.voice import AgentSession, Agent
from livekit.agents.llm.realtime import RealtimeError
from livekit.plugins import google

# Local Imports
from agent_state import (
    is_awake,
    check_auto_sleep,
    process_input,
    get_state,
    update_activity,
    get_preferred_language,
    load_state_from_file
)
import tools
from tools import (
    company_info,
    get_weather,
    send_email,
    listen_for_commands,
    get_employee_details,
    capture_visitor_photo,
    get_visitor_log,
    search_web,
)

# Safely handle face tool imports
face_verify = getattr(tools, 'face_verify', None)
register_employee_face = getattr(tools, 'register_employee_face', None)

from agent_state import verified_user_name, verified_user_id
from flow_manager import flow_manager, FlowState, UserType
from prompts import AGENT_INSTRUCTION
from language_utils import get_message

# Load environment variables
load_dotenv()

# Set logging to INFO to reduce noise
logging.basicConfig(level=logging.INFO)

# 🔊 CLARA CONFIG 
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")

# -------------------------
# Localized Message Sanitizer
# -------------------------
def _sanitize_response_text(text: str) -> str:
    if not text:
        return text
    lang = get_preferred_language()
    lowered = text.lower()
    
    # Map common phrases to localized messages
    replacements = (
        ("i am sorry, i am not able to understand", "language_support_affirm"),
        ("i only speak english", "language_support_affirm"),
        ("could you please speak in english", "language_support_affirm"),
        ("i prefer to speak in tamil", "language_support_affirm"),
        ("prefer to speak in hindi", "language_support_affirm"),
        ("prefer to speak in telugu", "language_support_affirm"),
    )
    for phrase, message_key in replacements:
        if phrase in lowered:
            return get_message(message_key, lang)
    return text

# -------------------------
# Optimized Flow Tools (Direct In-Process Calls for Speed)
# -------------------------
@function_tool
async def start_reception_flow():
    """Start the reception flow - used when wake word is detected"""
    success, message = flow_manager.process_wake_word_detected()
    return message

@function_tool
async def classify_user_type(user_input: str):
    """Classify user as employee or visitor based on their input"""
    # ⚡ MODIFIED: Call flow_manager directly for zero latency (bypass HTTP)
    try:
        success, response, next_state = flow_manager.process_user_classification(user_input)
        print(f"✅ [Agent] Classify Result: {response} (Next State: {next_state})")
        return response or "Understood. Please wait while I process that."
    except Exception as e:
        print(f"⚠️ [Agent] Classify Local Error: {e}")
        return "I'm having trouble processing that classification right now."

@function_tool
async def collect_visitor_info(name: str = None, phone: str = None, purpose: str = None, host: str = None):
    """Update visitor registration details. Call this with any new info you hear."""
    # ⚡ MODIFIED: Call flow_manager directly (bypass HTTP)
    try:
        success, response, next_state = flow_manager.process_visitor_info(name, phone, purpose, host)
        print(f"✅ [Agent] Visitor Info Result: {response}")
        return response
    except Exception as e:
        print(f"⚠️ [Agent] Visitor Tool Error: {e}")
        return "I'm having trouble updating your registration info."

# -------------------------
# Define the Assistant Agent
# -------------------------
class Assistant(Agent):
    def __init__(self):
        # Tools are defined globally but gathered here for the Assistant
        tool_list = [
            start_reception_flow,
            classify_user_type,
            collect_visitor_info,
            company_info,
            get_weather,
            search_web,
            send_email,
            listen_for_commands,
            get_employee_details,
            register_employee_face,
            face_verify,
            capture_visitor_photo,
            get_visitor_log,
        ]
        
        # Filter out optional tools that may not be available
        tool_list = [tool for tool in tool_list if tool is not None]

        super().__init__(
            instructions=AGENT_INSTRUCTION,
            llm=google.beta.realtime.RealtimeModel(
                model=os.getenv("GOOGLE_MODEL_NAME", "gemini-2.0-flash-exp"),
                voice="Aoede",
                temperature=0.3,
            ),
            tools=tool_list,
        )

    async def handle_message(self, message):
        """Override handle_message to manage Clara's wake/sleep and flow states."""
        user_text = message.text if hasattr(message, 'text') else str(message)
        load_state_from_file() # Ensure state is in sync with server
        
        # 1. Update activity timestamp
        update_activity()
        lang = get_preferred_language()
        
        # 2. Get current flow state
        session = flow_manager.get_current_session()
        state = session.current_state if session else None
        print(f"🔍 [Agent] Received: '{user_text}' | State: {state}")

        # 🚀 3. Wake Word Detection (If sleeping)
        if not is_awake():
            if "clara" in user_text.lower() or "hey" in user_text.lower():
                print("🌟 [Agent] Wake word detected!")
                # Start flow immediately
                success, response = flow_manager.process_wake_word_detected()
                return _sanitize_response_text(response)
            return None # Ignore everything else while sleeping

        # 🚀 4. Flow-Based Handling (Initial State)
        if session and session.current_state == FlowState.USER_CLASSIFICATION:
            # Let the LLM handle classification using tools
            llm_response = await self.llm.chat(user_text)
            return _sanitize_response_text(llm_response)

        # 🚀 5. Fallback to General LLM Chat
        try:
            llm_response = await self.llm.chat(user_text)
            return _sanitize_response_text(llm_response)
        except Exception as e:
            print(f"⚠️ LLM Error: {e}")
            return get_message("language_support_affirm", lang)

# -------------------------
# LiveKit Entrypoint
# -------------------------
async def entrypoint(ctx: JobContext):
    load_state_from_file()
    print(f"🤖 Clara Agent starting in room: {ctx.room.name}")
    print(f"⚡ Optimized In-Process Tools enabled for Low Latency")
    
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    
    assistant = Assistant()
    
    # We use AgentSession for the 1.5.1 stable protocol
    # ensuring we use the assistant's configured llm/tools
    session = AgentSession(
        llm=assistant.llm,
        userdata=assistant
    )
    
    await session.start(assistant, room=ctx.room)
    print(f"✅ Clara ready! Mode: Realtime Gemini")
    
    import asyncio
    await asyncio.Event().wait()

if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))