#!/bin/bash
cd /mnt/c/Users/user/Desktop/molcaht/molchat/v3/frontend
lsof -ti :3000 | xargs kill -9 2>/dev/null || true
sleep 1

WSL_IP=$(hostname -I | awk '{print $1}')
if [ -z "$WSL_IP" ]; then
  echo "Failed to detect WSL IP"
  exit 1
fi

cat > .env.local <<EOF
NEXT_PUBLIC_API_URL=/molchat
NEXT_PUBLIC_WS_URL=/molchat
NEXT_PUBLIC_APP_NAME=MolChat
EOF

if ! npm run build > /tmp/molchat-frontend-build.log 2>&1; then
  echo "Frontend build failed"
  echo "Log: /tmp/molchat-frontend-build.log"
  tail -n 40 /tmp/molchat-frontend-build.log
  exit 1
fi

nohup npx next start -H 0.0.0.0 -p 3000 > /tmp/molchat-frontend.log 2>&1 &
echo "Frontend PID: $!"
echo "Log: /tmp/molchat-frontend.log"
echo "Build Log: /tmp/molchat-frontend-build.log"
echo "WSL URL: http://$WSL_IP:3000/molchat"
