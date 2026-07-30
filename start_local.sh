#!/usr/bin/env bash
# Run the scanner in the background on your own Mac/Linux machine, and keep
# the machine from sleeping while it runs. Logs go to scanner.log.
#
# Usage:
#   chmod +x start_local.sh
#   ./start_local.sh
#
# To stop it later:
#   pkill -f main_loop.py

set -e
cd "$(dirname "$0")"

if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
fi

if [ -z "$DISCORD_WEBHOOK_URL" ]; then
  echo "Warning: DISCORD_WEBHOOK_URL is not set. Alerts will just print to the log instead of sending."
fi

if [[ "$OSTYPE" == "darwin"* ]]; then
  echo "Starting scanner with caffeinate (prevents macOS sleep while this runs)..."
  nohup caffeinate -i python3 main_loop.py >> scanner.log 2>&1 &
else
  echo "Starting scanner (Linux). Note: this does NOT prevent your machine from"
  echo "suspending -- check your power/lid-close settings if it's a laptop."
  nohup python3 main_loop.py >> scanner.log 2>&1 &
fi

echo "Started with PID $!. Tailing scanner.log (Ctrl+C to stop watching, process keeps running):"
sleep 1
tail -f scanner.log
