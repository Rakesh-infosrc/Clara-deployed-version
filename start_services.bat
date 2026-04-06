@echo off
echo 🤖 Starting Clara Virtual Receptionist Services
echo ====================================================

echo 🚀 Starting Backend Agent (Worker)...
cd /d "%~dp0backend"
start "Clara Agent Worker" cmd /k ".\venv_new\Scripts\python.exe main.py"

echo 🔑 Starting Token Server (FastAPI)...
start "Clara Token Server" cmd /k "set PYTHONPATH=%~dp0backend\src&& .\venv_new\Scripts\python.exe src\server.py"

echo Waiting 5 seconds for services to initialize...
timeout /t 5 /nobreak

echo 🌐 Starting Frontend...
cd /d "%~dp0frontend"  
start "Clara Frontend" cmd /k "npm run dev"

echo ✅ Services started!
echo.
echo 🔧 Configuration:
echo - Agent Name: clara-receptionist
echo - LiveKit Server: wss://fridayjarvis-nxz35tbu.livekit.cloud
echo - API Key: API5pBVs37c2cTU
echo.
echo 💬 Usage:
echo 1. Open http://localhost:3000 in your browser
echo 2. Click 'START CALL' button  
echo 3. Say 'Hey Clara' to wake up the agent
echo 4. Clara will ask: 'Are you an Employee or a Visitor?'
echo 5. Respond accordingly to trigger the appropriate flow
echo.
echo 🎯 The agent should now connect properly!
pause