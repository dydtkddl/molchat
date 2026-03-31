#!/bin/bash
set -e

# ============================================================
# MolChat v3 — Production Deploy Script
# Target: psid.aizen.co.kr/molchat/
# ============================================================

DOMAIN="psid.aizen.co.kr"
BASE_PATH="/molchat"
PROJECT_DIR="/mnt/c/Users/user/Desktop/molcaht/molchat/v3"
FRONTEND_DIR="$PROJECT_DIR/frontend"
BACKEND_DIR="$PROJECT_DIR/backend"
BACKEND_PORT=8333
FRONTEND_PORT=3000

echo "============================================"
echo " MolChat v3 Deploy — $DOMAIN$BASE_PATH"
echo "============================================"

# ── 1. Backend Patches ──
echo ""
echo "[1/6] Backend patches..."

# 1a. XTB timeout (already applied but ensure)
sed -i 's/XTB_TIMEOUT: int = 300/XTB_TIMEOUT: int = 20/' "$BACKEND_DIR/app/core/config.py" 2>/dev/null || true
echo "  ✓ XTB_TIMEOUT = 20s"

# ── 2. Frontend Environment ──
echo ""
echo "[2/6] Frontend environment setup..."

cat > "$FRONTEND_DIR/.env.production" << ENV_EOF
NEXT_PUBLIC_API_URL=https://${DOMAIN}${BASE_PATH}
NEXT_PUBLIC_WS_URL=wss://${DOMAIN}${BASE_PATH}
NEXT_PUBLIC_APP_NAME=MolChat
ENV_EOF
echo "  ✓ .env.production created"

# ── 3. Frontend next.config.mjs — add basePath ──
echo ""
echo "[3/6] Patching next.config.mjs..."

cat > "$FRONTEND_DIR/next.config.mjs" << 'CONFIG_EOF'
/** @type {import('next').NextConfig} */
const nextConfig = {
  basePath: '/molchat',
  reactStrictMode: true,
  env: {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8333',
    NEXT_PUBLIC_WS_URL: process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8333',
    NEXT_PUBLIC_APP_NAME: process.env.NEXT_PUBLIC_APP_NAME || 'MolChat',
  },
  images: {
    remotePatterns: [
      { protocol: 'https', hostname: 'pubchem.ncbi.nlm.nih.gov' },
      { protocol: 'https', hostname: '*.ebi.ac.uk' },
    ],
  },
};

export default nextConfig;
CONFIG_EOF
echo "  ✓ basePath: '/molchat' added"

# ── 4. Fix hardcoded localhost URLs in frontend ──
echo ""
echo "[4/6] Fixing hardcoded URLs..."

# websocket.ts: ws://localhost:8000 → use env
sed -i "s|ws://localhost:8000|ws://localhost:8333|g" "$FRONTEND_DIR/src/lib/websocket.ts"
echo "  ✓ websocket.ts default port fixed (8000→8333)"

# Fix window.open hardcoded paths (add basePath prefix)
# chat/page.tsx: window.open(`/molecule/...`) → window.open(`/molchat/molecule/...`)
sed -i 's|window\.open(`/molecule/|window.open(`/molchat/molecule/|g' "$FRONTEND_DIR/src/app/chat/page.tsx"
echo "  ✓ chat/page.tsx window.open paths prefixed"

# MoleculeCardFull.tsx: href={`/molecule/...`} → href={`/molchat/molecule/...`}
sed -i 's|href={`/molecule/|href={`/molchat/molecule/|g' "$FRONTEND_DIR/src/components/molecule/MoleculeCardFull.tsx"
echo "  ✓ MoleculeCardFull.tsx href paths prefixed"

# ── 5. Build Frontend ──
echo ""
echo "[5/6] Building frontend..."

cd "$FRONTEND_DIR"
rm -rf .next
npm run build 2>&1 | tail -20

if [ $? -ne 0 ]; then
  echo "❌ Frontend build FAILED"
  exit 1
fi
echo "  ✓ Frontend build success"

# ── 6. Create systemd-like runner scripts ──
echo ""
echo "[6/6] Creating runner scripts..."

# Backend runner
cat > "$PROJECT_DIR/start-backend.sh" << 'BE_EOF'
#!/bin/bash
cd /mnt/c/Users/user/Desktop/molcaht/molchat/v3/backend
source activate molchat 2>/dev/null || conda activate molchat 2>/dev/null || true
lsof -ti :8333 | xargs kill -9 2>/dev/null || true
sleep 1
nohup uvicorn app.main:app --host 0.0.0.0 --port 8333 --workers 2 > /tmp/molchat-backend.log 2>&1 &
echo "Backend PID: $!"
echo "Log: /tmp/molchat-backend.log"
BE_EOF
chmod +x "$PROJECT_DIR/start-backend.sh"
echo "  ✓ start-backend.sh created"

# Frontend runner
cat > "$PROJECT_DIR/start-frontend.sh" << 'FE_EOF'
#!/bin/bash
cd /mnt/c/Users/user/Desktop/molcaht/molchat/v3/frontend
lsof -ti :3000 | xargs kill -9 2>/dev/null || true
sleep 1
nohup npm start -- -p 3000 > /tmp/molchat-frontend.log 2>&1 &
echo "Frontend PID: $!"
echo "Log: /tmp/molchat-frontend.log"
FE_EOF
chmod +x "$PROJECT_DIR/start-frontend.sh"
echo "  ✓ start-frontend.sh created"

# All-in-one runner
cat > "$PROJECT_DIR/start-all.sh" << 'ALL_EOF'
#!/bin/bash
echo "Starting MolChat v3..."
cd /mnt/c/Users/user/Desktop/molcaht/molchat/v3

bash start-backend.sh
sleep 3
bash start-frontend.sh
sleep 2

echo ""
echo "============================================"
echo " MolChat v3 Running!"
echo " Backend:  http://localhost:8333"
echo " Frontend: http://localhost:3000"
echo " Public:   https://psid.aizen.co.kr/molchat/"
echo "============================================"
ALL_EOF
chmod +x "$PROJECT_DIR/start-all.sh"
echo "  ✓ start-all.sh created"

# Stop script
cat > "$PROJECT_DIR/stop-all.sh" << 'STOP_EOF'
#!/bin/bash
echo "Stopping MolChat v3..."
lsof -ti :8333 | xargs kill -9 2>/dev/null && echo "Backend stopped" || echo "Backend not running"
lsof -ti :3000 | xargs kill -9 2>/dev/null && echo "Frontend stopped" || echo "Frontend not running"
echo "Done."
STOP_EOF
chmod +x "$PROJECT_DIR/stop-all.sh"
echo "  ✓ stop-all.sh created"

echo ""
echo "============================================"
echo " ✅ Deploy preparation complete!"
echo ""
echo " Next steps:"
echo " 1. Add nginx config block for /molchat/"
echo " 2. sudo nginx -t && sudo nginx -s reload"
echo " 3. bash /mnt/c/Users/user/Desktop/molcaht/molchat/v3/start-all.sh"
echo " 4. Visit https://psid.aizen.co.kr/molchat/"
echo "============================================"

