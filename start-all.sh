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
