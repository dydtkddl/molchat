#!/bin/bash
echo "Stopping MolChat v3..."
lsof -ti :8333 | xargs kill -9 2>/dev/null && echo "Backend stopped" || echo "Backend not running"
lsof -ti :3000 | xargs kill -9 2>/dev/null && echo "Frontend stopped" || echo "Frontend not running"
echo "Done."
