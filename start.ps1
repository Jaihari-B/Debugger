# Start the Flask backend
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot'; .\venv\Scripts\python backend\app.py"

# Start the React frontend dev server
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\frontend'; npm run dev"

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  DebugAgent is starting up!" -ForegroundColor Green
Write-Host "  Backend  → http://localhost:5000" -ForegroundColor Yellow
Write-Host "  Frontend → http://localhost:5173" -ForegroundColor Yellow
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Open http://localhost:5173 in your browser" -ForegroundColor White
