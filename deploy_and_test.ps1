# PowerShell deployment script for AI-OS GAIA Benchmark
# Usage: .\deploy_and_test.ps1

$SERVER_IP = "69.19.136.120"
$SERVER_USER = "ubuntu"
$PEM_FILE = "C:\Users\brind\Downloads\temporary (23).pem"
$NUM_QUESTIONS = 3

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "🚀 AI-OS DEPLOYMENT & BENCHMARK TEST" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "Server: $SERVER_IP"
Write-Host "Questions: $NUM_QUESTIONS"
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Create deployment package
Write-Host "📦 Creating deployment package..." -ForegroundColor Yellow
$deployFiles = @(
    "*.py",
    "models",
    "execution",
    "security",
    "memory",
    "critic",
    "control",
    "tools",
    "requirements.txt"
)

# Use tar (available in Windows 10+)
tar -czf ai-os-deploy.tar.gz @deployFiles 2>$null
Write-Host "✅ Package created" -ForegroundColor Green

# Step 2: Upload to server
Write-Host ""
Write-Host "📤 Uploading to server..." -ForegroundColor Yellow
scp -i $PEM_FILE -o StrictHostKeyChecking=no ai-os-deploy.tar.gz "${SERVER_USER}@${SERVER_IP}:~/"
Write-Host "✅ Upload complete" -ForegroundColor Green

# Step 3: Deploy and run
Write-Host ""
Write-Host "🔧 Deploying and running benchmark..." -ForegroundColor Yellow

$deployScript = @"
set -e
echo '📂 Extracting...'
mkdir -p ~/ai-os
cd ~/ai-os
tar -xzf ~/ai-os-deploy.tar.gz
rm ~/ai-os-deploy.tar.gz

echo '🐍 Setting up Python...'
python3 -m venv venv 2>/dev/null || true
source venv/bin/activate

echo '📦 Installing dependencies...'
pip install --upgrade pip -q
pip install -q groq python-dotenv datasets pandas sentence-transformers pydantic

echo '🔑 Setting up environment...'
if [ ! -f .env ]; then
    echo 'GROQ_API_KEY=\$GROQ_API_KEY' > .env
fi

echo ''
echo '=========================================='
echo '🧪 RUNNING GAIA MINI-BENCHMARK'
echo '=========================================='
echo ''

python3 test_gaia_mini.py --questions $NUM_QUESTIONS

echo ''
echo '✅ BENCHMARK COMPLETE'
echo ''
echo '📊 Results:'
ls -t gaia_mini_results_*.txt 2>/dev/null | head -1 | xargs cat || echo 'No results file found'
"@

ssh -i $PEM_FILE -o StrictHostKeyChecking=no "${SERVER_USER}@${SERVER_IP}" $deployScript

Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "✅ DEPLOYMENT & TEST COMPLETE" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
