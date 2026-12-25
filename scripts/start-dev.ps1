$root = "C:\Users\rohit\OneDrive\Desktop\InterviewLoop"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev"
Write-Host "InterviewLoop backend (http://127.0.0.1:8000) and frontend (http://localhost:5173) starting..."
