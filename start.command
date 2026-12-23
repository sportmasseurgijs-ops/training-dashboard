#!/bin/bash
cd "$(dirname "$0")"
if ! curl -s -o /dev/null http://localhost:8502; then
  nohup .venv/bin/streamlit run app.py --server.port 8502 --server.address 0.0.0.0 --server.headless true > server.log 2>&1 < /dev/null &
  disown
  for i in $(seq 1 20); do curl -s -o /dev/null http://localhost:8502 && break; sleep 0.5; done
fi
open http://localhost:8502
