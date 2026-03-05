# Quick Start Guide

Get AI-OS running in 5 minutes.

---

## Prerequisites

- Ubuntu 22.04 (or compatible Linux)
- Python 3.10+
- Groq API key ([get one here](https://console.groq.com))

---

## Installation

### Step 1: Deploy code to server
```bash
scp -i your_key.pem -r ai-os/ ubuntu@YOUR_SERVER_IP:/home/ubuntu/
```

### Step 2: SSH to server
```bash
ssh -i your_key.pem ubuntu@YOUR_SERVER_IP
```

### Step 3: Install dependencies
```bash
cd /home/ubuntu/ai-os
pip install groq pydantic python-dotenv Pillow
```

### Step 4: Configure API key
```bash
echo "GROQ_API_KEY=gsk_your_key_here" > .env
```

---

## Run Tests

### Autonomous Test (RECOMMENDED)
**The agent plans everything itself from just a goal:**

```bash
python3 autonomous_test.py
```

Expected output:
```
======================================================================
AUTONOMOUS AGENT
======================================================================

GOAL: Install Nginx web server...

[Step 1] Agent thinking...
   Action: command_run
   Params: {'command': 'sudo apt update'}
   ✓ Success: ...

[Step 2] Agent thinking...
   Action: command_run
   Params: {'command': 'sudo apt install nginx'}
   ✓ Success: Nginx installed...
```

### Guided SysAdmin Test
**Hand-holding test with explicit action types:**

```bash
python3 test_sysadmin.py
```

---

## Verify Installation

### Check Nginx is running
```bash
sudo systemctl status nginx
```

### Test HTTP response
```bash
curl http://localhost
```

### View thinking log
```bash
cat logs/thinking.log
```

---

## Common Issues

### Issue: Permission denied for pip
**Solution**: Use user installation
```bash
pip install --user groq pydantic python-dotenv Pillow
```

### Issue: python3-venv not found
**Solution**: Install package
```bash
sudo apt-get install python3-venv
```

### Issue: Groq API key error
**Solution**: Check .env file
```bash
cat .env
# Should show: GROQ_API_KEY=gsk_...
```

### Issue: Port 22 timeout
**Solution**: Check firewall allows SSH
```bash
sudo ufw allow 22/tcp
sudo ufw enable
```

---

## Next Steps

1. **Customize goals**: Edit `autonomous_test.py` line 128
2. **Change model**: Edit `autonomous_test.py` line 25
3. **Add actions**: Create new action types in `models/action_schema.py`
4. **Deploy production**: Set up Docker container (see `ARCHITECTURE.md`)

---

## Quick Reference

### File Locations
- **Main code**: `/home/ubuntu/ai-os/`
- **Logs**: `/home/ubuntu/ai-os/logs/`
- **Config**: `/home/ubuntu/ai-os/.env`

### Key Files
- `autonomous_test.py` - Autonomous agent loop
- `test_sysadmin.py` - Guided test
- `models/two_stream_caller.py` - Model interface
- `execution/action_router.py` - Action execution

### Logs
- `logs/thinking.log` - Model's reasoning
- `logs/execution.log` - Execution results

---

**Questions?** Check `ARCHITECTURE.md` for detailed documentation.
