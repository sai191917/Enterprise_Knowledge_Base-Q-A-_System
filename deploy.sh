#!/usr/bin/env bash
# =============================================================================
# deploy.sh  –  One-shot EC2 setup & app launch
# Run as: bash deploy.sh
# Tested on: Amazon Linux 2023, Ubuntu 22.04 LTS
# =============================================================================
set -euo pipefail

APP_DIR="$HOME/enterprise-rag"
PORT=8501

echo "=== [1/6] System packages ==="
if command -v apt-get &>/dev/null; then
    sudo apt-get update -q
    sudo apt-get install -y python3-pip python3-venv git
else
    sudo yum update -y -q
    sudo yum install -y python3-pip git
fi

echo "=== [2/6] App directory ==="
mkdir -p "$APP_DIR"
cp -r ./* "$APP_DIR/"
cd "$APP_DIR"

echo "=== [3/6] Python virtual environment ==="
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo "=== [4/6] Environment variables ==="
# ── Edit these before running ──────────────────────────────────────────────────
export AWS_REGION="us-east-1"
export KNOWLEDGE_BASE_ID="YOUR_KB_ID_HERE"      # <── replace
export MODEL_ID="anthropic.claude-3-5-sonnet-20241022-v2:0"
export MAX_RESULTS="5"
export S3_BUCKET_NAME="your-company-kb-docs"    # <── replace
# ──────────────────────────────────────────────────────────────────────────────
# NOTE: Do NOT set AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY here.
# Attach an IAM Role to the EC2 instance instead (best practice).

echo "=== [5/6] Security group reminder ==="
echo "⚠️  Make sure EC2 security group allows inbound TCP on port $PORT"
echo "    AWS Console → EC2 → Security Groups → Inbound rules → Add rule"
echo "    Type: Custom TCP, Port: $PORT, Source: your IP or 0.0.0.0/0"

echo "=== [6/6] Launching Streamlit app ==="
nohup streamlit run app.py \
    --server.port "$PORT" \
    --server.address 0.0.0.0 \
    --server.headless true \
    --browser.gatherUsageStats false \
    > streamlit.log 2>&1 &

echo ""
echo "✅ App launched! PID: $!"
echo "   Access at: http://$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4):$PORT"
echo "   Logs:      tail -f $APP_DIR/streamlit.log"
