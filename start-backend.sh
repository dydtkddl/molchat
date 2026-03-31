#!/bin/bash
cd /mnt/c/Users/user/Desktop/molcaht/molchat/v3/backend
source activate molchat 2>/dev/null || conda activate molchat 2>/dev/null || true
lsof -ti :8333 | xargs kill -9 2>/dev/null || true
sleep 1
nohup uvicorn app.main:app --host 0.0.0.0 --port 8333 --workers 2 > /tmp/molchat-backend.log 2>&1 &
echo "Backend PID: $!"
echo "Log: /tmp/molchat-backend.log"
