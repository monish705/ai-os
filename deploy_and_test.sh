#!/bin/bash
# Deploy AI-OS to server and run GAIA mini-benchmark

set -e  # Exit on error

SERVER_IP="69.19.136.120"
SERVER_USER="ubuntu"
PEM_FILE="$1"
NUM_QUESTIONS="${2:-3}"  # Default to 3 questions

echo "=========================================="
echo "🚀 AI-OS DEPLOYMENT & BENCHMARK TEST"
echo "=========================================="
echo "Server: $SERVER_IP"
echo "Questions: $NUM_QUESTIONS"
echo "=========================================="
echo ""

# Validate PEM file
if [ -z "$PEM_FILE" ]; then
    echo "❌ Error: PEM file path required"
    echo "Usage: ./deploy_and_test.sh <path_to_pem> [num_questions]"
    exit 1
fi

if [ ! -f "$PEM_FILE" ]; then
    echo "❌ Error: PEM file not found: $PEM_FILE"
    exit 1
fi

# Fix PEM permissions
chmod 400 "$PEM_FILE"
echo "✅ PEM file permissions set"

# Create deployment package
echo ""
echo "📦 Creating deployment package..."
cd "$(dirname "$0")"
tar -czf ai-os-deploy.tar.gz \
    *.py \
    models/ \
    execution/ \
    security/ \
    memory/ \
    critic/ \
    control/ \
    tools/ \
    workspace/ \
    requirements.txt \
    2>/dev/null || true

echo "✅ Package created: ai-os-deploy.tar.gz"

# Upload to server
echo ""
echo "📤 Uploading to server..."
scp -i "$PEM_FILE" -o StrictHostKeyChecking=no \
    ai-os-deploy.tar.gz \
    "$SERVER_USER@$SERVER_IP:~/"

echo "✅ Upload complete"

# Deploy and run on server
echo ""
echo "🔧 Deploying and running on server..."
ssh -i "$PEM_FILE" -o StrictHostKeyChecking=no "$SERVER_USER@$SERVER_IP" << 'ENDSSH'
set -e

echo "📂 Extracting deployment..."
mkdir -p ~/ai-os
cd ~/ai-os
tar -xzf ~/ai-os-deploy.tar.gz
rm ~/ai-os-deploy.tar.gz

echo "🐍 Setting up Python environment..."
# Install system dependencies
sudo apt-get update -qq
sudo apt-get install -y python3-pip python3-venv -qq

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

echo "📦 Installing Python dependencies..."
pip install --upgrade pip -q
pip install -q \
    groq \
    python-dotenv \
    datasets \
    pandas \
    sentence-transformers \
    pydantic

echo "🔑 Setting up environment..."
# Check for GROQ_API_KEY
if [ -z "$GROQ_API_KEY" ]; then
    echo "⚠️  WARNING: GROQ_API_KEY not set in environment"
    echo "Please set it: export GROQ_API_KEY='your-key-here'"
    echo "Or add to ~/.bashrc"
fi

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "GROQ_API_KEY=${GROQ_API_KEY}" > .env
    echo "✅ Created .env file"
fi

echo ""
echo "=========================================="
echo "🧪 RUNNING GAIA MINI-BENCHMARK"
echo "=========================================="
echo ""

# Run the benchmark
python3 test_gaia_mini.py --questions NUM_QUESTIONS_PLACEHOLDER

echo ""
echo "=========================================="
echo "✅ BENCHMARK COMPLETE"
echo "=========================================="

# Show results
echo ""
echo "📊 Latest results:"
ls -lt gaia_mini_results_*.txt | head -1 | awk '{print $NF}' | xargs cat

ENDSSH

# Replace placeholder with actual number
ssh -i "$PEM_FILE" -o StrictHostKeyChecking=no "$SERVER_USER@$SERVER_IP" \
    "sed -i 's/NUM_QUESTIONS_PLACEHOLDER/$NUM_QUESTIONS/g' ~/ai-os/deploy_and_test.sh" 2>/dev/null || true

echo ""
echo "=========================================="
echo "✅ DEPLOYMENT & TEST COMPLETE"
echo "=========================================="
echo ""
echo "To view results on server:"
echo "  ssh -i $PEM_FILE $SERVER_USER@$SERVER_IP 'cat ~/ai-os/gaia_mini_results_*.txt'"
echo ""
echo "To run again:"
echo "  ssh -i $PEM_FILE $SERVER_USER@$SERVER_IP 'cd ~/ai-os && source venv/bin/activate && python3 test_gaia_mini.py --questions 3'"
