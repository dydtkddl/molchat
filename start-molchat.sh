#!/bin/bash
# ============================================================
# MolChat v3 — Auto Start Script
# WSL 시작 시 또는 수동으로 실행
# ============================================================
## wsl
PROJECT_DIR="/mnt/c/Users/user/Desktop/molcaht/molchat/v3"
LOG_DIR="/tmp"
## window
PROJECT_DIR="C:/Users/user/Desktop/molcaht/molchat/v3"
LOG_DIR="/tmp"

echo "============================================"
echo " MolChat v3 Starting..."
echo " $(date)"
echo "============================================"

# ── 1. Kill existing processes ──
echo "[1/4] Cleaning up old processes..."
fuser -k 8333/tcp 2>/dev/null
fuser -k 3000/tcp 2>/dev/null
sleep 2

# ── 2. Activate conda ──
echo "[2/4] Activating conda environment..."
source ~/miniconda3/etc/profile.d/conda.sh
conda activate molchat

# ── 3. Start Backend ──
echo "[3/4] Starting backend (port 8333)..."
cd "$PROJECT_DIR/backend"
nohup uvicorn app.main:app --host 0.0.0.0 --port 8333 --workers 2 \
  > "$LOG_DIR/molchat-backend.log" 2>&1 &
BACKEND_PID=$!
echo "  Backend PID: $BACKEND_PID"

# Wait for backend to be ready
echo "  Waiting for backend..."
for i in $(seq 1 30); do
  if curl -s -m 15 http://localhost:8333/api/v1/health > /dev/null 2>&1; then
    echo "  ✅ Backend ready! (${i}s)"
    break
  fi
  sleep 1
  if [ $i -eq 30 ]; then
    echo "  ⚠️ Backend not ready after 30s, continuing anyway..."
  fi
done

# ── 4. Start Frontend ──
echo "[4/4] Starting frontend (port 3000)..."
cd "$PROJECT_DIR/frontend"
WSL_IP=$(hostname -I | awk '{print $1}')
if [ -z "$WSL_IP" ]; then
  echo "  ❌ Failed to detect WSL IP"
  exit 1
fi

cat > "$PROJECT_DIR/frontend/.env.local" <<EOF
NEXT_PUBLIC_API_URL=/molchat
NEXT_PUBLIC_WS_URL=/molchat
NEXT_PUBLIC_APP_NAME=MolChat
EOF

echo "  WSL IP: $WSL_IP"
echo "  Building frontend..."
if ! npm run build > "$LOG_DIR/molchat-frontend-build.log" 2>&1; then
  echo "  ❌ Frontend build failed"
  echo "     Log: $LOG_DIR/molchat-frontend-build.log"
  tail -n 40 "$LOG_DIR/molchat-frontend-build.log"
  exit 1
fi

nohup npx next start -H 0.0.0.0 -p 3000 \
  > "$LOG_DIR/molchat-frontend.log" 2>&1 &
FRONTEND_PID=$!
echo "  Frontend PID: $FRONTEND_PID"

sleep 3

# ── Verify ──
echo ""
echo "============================================"
BACK_OK=$(curl -s -m 15 -o /dev/null -w "%{http_code}" http://localhost:8333/api/v1/health 2>/dev/null)
FRONT_OK=$(curl -s -m 15 -o /dev/null -w "%{http_code}" http://localhost:3000/molchat 2>/dev/null)

if [ "$BACK_OK" = "200" ]; then
  echo " ✅ Backend:  http://localhost:8333 (OK)"
else
  echo " ❌ Backend:  http://localhost:8333 (HTTP $BACK_OK)"
fi

if [ "$FRONT_OK" = "200" ]; then
  echo " ✅ Frontend: http://localhost:3000/molchat (OK)"
else
  echo " ❌ Frontend: http://localhost:3000/molchat (HTTP $FRONT_OK)"
fi

echo " ✅ WSL URL:   http://$WSL_IP:3000/molchat"

echo " 🌐 Public:   http://psid.aizen.co.kr/molchat"
echo ""
echo " Logs:"
   echo "   Backend:  tail -f $LOG_DIR/molchat-backend.log"
echo "   Frontend: tail -f $LOG_DIR/molchat-frontend.log"
echo "   Build:    tail -f $LOG_DIR/molchat-frontend-build.log"
echo "============================================"
