# 🤖 Clara Virtual Receptionist - End-to-End System Map

This document outlines the architecture and execution flow for Clara, ensuring near-zero latency and robust face verification on Windows.

---

## 🔍 Code-Level Execution Flow (Root Map)

The following map traces the execution from the initial CLI command down to the AI session:

1.  **`main.py`** 
    *   Imports `cli`, `WorkerOptions`, and `entrypoint` from `src.agent`.
    *   Calls `cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))`.
    *   Registers the worker with the LiveKit server.

2.  **`src/agent.py` → `entrypoint(ctx: JobContext)`**
    *   Worker receives a "Job" (new participant).
    *   `ctx.connect()`: Joins the LiveKit audio/video room.
    *   `Assistant()`: Instantiates the AI brain (filters available tools).
    *   `VoiceAssistant()`: Initializes the Gemini Audio engine with the Assistant.
    *   `session.start(assistant, room)`: Binds the AI to the live audio stream.

3.  **`src/agent.py` → `Assistant` Class**
    *   `__init__`: Dynamic tool-filtering (skips missing face-recognition libraries).
    *   `handle_message`: Processes Realtime audio transcripts from Gemini.
    *   `tools`: Executes the parallel AWS Rekognition tools when triggered.

---

## ⚡ End-to-End Verification Flow

When you tap **"Employee Mode"** and look at the camera, the following happens:

1.  **Frontend**: Triggers `POST /dispatch` to `server.py`.
2.  **server.py**: Updates the local `flow_signal.json` state to **Employee Mode**.
3.  **main.py**: AI Agent detects the signal change.
4.  **Face Search**: The Agent triggers **`face_verify`** in `src/tools/face_recognition.py`.
5.  **Multi-threaded AWS Call**: The tool starts **10 parallel comparisons** across all employee photos in S3.
6.  **Match Found**: If Similarity > 75%, it grabs the ID (e.g., `1307`).
7.  **Database Lookup**: It fetches the real name from **`zenith-hr-employees`** DynamoDB to say "Welcome back, Rakesh!".

---

## 🚀 Speed Optimization Features
*   **Multithreaded Scanning**: Red-hot speed (< 2 seconds) by scanning all photos simultaneously.
*   **AWS Rekognition Fallback**: Offloads computer vision from the local Windows machine.
*   **In-Memory Tools**: No slow HTTP requests between the agent and the flow manager.

---

## 📋 Startup Instructions

1.  **Terminal 1 (Frontend)**: 
    ```powershell
    cd frontend; pnpm run dev
    ```
2.  **Terminal 2 (Server)**:
    ```powershell
    cd backend/src; python .\server.py
    ```
3.  **Terminal 3 (Agent)**:
    ```powershell
    cd backend; python main.py dev
    ```

*Clara is now ready to assist you in English, Tamil, Telugu, and Hindi.*
