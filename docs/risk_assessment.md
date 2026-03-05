# 🔍 AI-OS Architecture Risk Assessment

**Pre-Benchmark Analysis** | 2026-02-03

---

## ✅ What's Working (Verified)

| Component | Status | Proof |
|:----------|:------:|:------|
| Critic Verification | ✅ | Detects file removal, 3-step verify flow |
| Snapshot/Rollback | ✅ | Restores files correctly |
| Policy Engine | ✅ | Blocks dangerous ops on both Linux & Windows |
| Web Search | ✅ | DuckDuckGo partial (Google API recommended) |
| mem0 Memory | ✅ | Stores/retrieves with Groq LLM |
| Two-Stream LLM | ✅ | Separates thinking from actions |

---

## ⚠️ Potential Failure Modes

### 🔴 HIGH RISK

#### 1. Web Search Captcha Blocking
```
RISK: Google/Bing will captcha the browser frequently
IMPACT: 80% of GAIA questions require web search
LIKELIHOOD: Very High (already seen in tests)
```
**Mitigation:**
- [ ] Integrate Serper.dev API ($50/mo, 10K searches)
- [ ] Or DuckDuckGo HTML API (free, less reliable)
- [ ] Add `search_api` action type alongside `browser_search`

---

#### 2. LLM Action Parsing Failures
```
RISK: LLM may output malformed JSON in <action> block
IMPACT: Agent gets stuck, can't execute
LIKELIHOOD: Medium (seen 1-2 times in testing)
```
**Mitigation:**
- [x] Already have _parse_two_streams with regex fallback
- [ ] Add retry loop (max 2 attempts) on parse failure
- [ ] Log malformed outputs for fine-tuning data

---

#### 3. File Path Mismatches (Windows vs Linux)
```
RISK: Agent uses Linux paths on Windows or vice versa
IMPACT: File operations fail silently
LIKELIHOOD: Medium-High on Windows runs
```
**Mitigation:**
- [ ] Add OS detection to action router
- [ ] Normalize paths with `os.path.normpath()`
- [ ] Add path validation before file operations

---

### 🟠 MEDIUM RISK

#### 4. Browser State Corruption
```
RISK: Playwright session dies mid-task
IMPACT: All browser actions fail until restart
LIKELIHOOD: Medium (flaky on long sessions)
```
**Mitigation:**
- [ ] Add `try/except` wrapper around all browser calls
- [ ] Auto-restart browser on session error
- [ ] Add browser health check before actions

---

#### 5. Memory Dimension Mismatch
```
RISK: mem0 vector store created with wrong embedding dimensions
IMPACT: Search/store fails with shape errors
LIKELIHOOD: Low (seen once, mitigated)
```
**Mitigation:**
- [x] Removed custom embedder, using mem0 defaults
- [ ] Add fallback to SQLite on mem0 errors (already exists)
- [ ] Clear stale vector stores on dimension errors

---

#### 6. Groq Rate Limiting
```
RISK: Hit Groq API rate limits on heavy benchmark
IMPACT: Requests fail, agent stalls
LIKELIHOOD: Medium (free tier = 30 req/min)
```
**Mitigation:**
- [ ] Add exponential backoff on 429 errors
- [ ] Reduce critic model calls (batch if possible)
- [ ] Consider paid Groq tier for benchmarks

---

### 🟡 LOW RISK

#### 7. Timeout Handling
```
RISK: Commands hang forever (network, disk, etc.)
IMPACT: Agent gets stuck on one step
LIKELIHOOD: Low (timeouts implemented)
```
**Mitigation:**
- [x] 10-second timeout on verification commands
- [x] 300-second overall task timeout
- [ ] Add per-action timeout (30s default)

---

#### 8. Snapshot Disk Space
```
RISK: Large files fill up snapshot directory
IMPACT: Rollback fails, disk full
LIKELIHOOD: Low (most files small)
```
**Mitigation:**
- [ ] Add max file size check (10MB limit)
- [ ] Periodically clean old snapshots

---

## 📊 Architecture Improvements

### Immediate (Before Benchmark)

| Priority | Fix | Effort | Impact |
|:--------:|:----|:------:|:------:|
| 1 | Add Search API fallback | 2 hrs | HIGH |
| 2 | Add retry on JSON parse fail | 30 min | MED |
| 3 | Add browser auto-restart | 1 hr | MED |

### Future (After Benchmark)

| Priority | Fix | Effort | Impact |
|:--------:|:----|:------:|:------:|
| 1 | Multi-agent orchestration | 1 week | HIGH |
| 2 | GPU-accelerated vision | 2 days | MED |
| 3 | Self-improvement loop | 2 weeks | HIGH |

---

## 🧠 Simulated Failure Scenarios

### Scenario A: "Find CEO of Company X"
```
Step 1: browser_search("CEO of Company X")
        → ⚠️ CAPTCHA triggered
Step 2: browser_read() 
        → Returns captcha page, not results
Step 3: Agent loops trying browser_read
        → ❌ TIMEOUT after 5 attempts
```
**Fix:** Search API bypasses browser completely

---

### Scenario B: "Create Python script for calculation"
```
Step 1: file_write("/tmp/calc.py", content)
        → ✅ File created
Step 2: command_run("python /tmp/calc.py")
        → ✅ Output captured
Step 3: Critic verifies with "cat /tmp/calc.py"
        → ⚠️ On Windows: "cat" not found
        → Agent marks as failed incorrectly
```
**Fix:** Already fixed - Critic uses OS-aware commands now ✅

---

### Scenario C: "Install and configure service"
```
Step 1: command_run("apt install nginx")
        → Linux only, fails on Windows
Step 2: ❌ Agent stuck on Linux-specific task
```
**Fix:** Depends on benchmark environment (Ubuntu expected)

---

## ✅ Pre-Benchmark Checklist

| # | Check | Status |
|:-:|:------|:------:|
| 1 | All 4 pre-benchmark tests pass | ✅ |
| 2 | GROQ_API_KEY set | ✅ |
| 3 | Playwright browsers installed | ✅ |
| 4 | mem0 initialized without errors | ✅ |
| 5 | Ubuntu server available | ⏳ (blocked) |
| 6 | Search API configured | ❌ (optional) |

---

## 📌 Recommendations

1. **Run on Ubuntu** - Most GAIA tasks assume Linux environment
2. **Add Search API** - Captcha will block browser search
3. **Monitor Rate Limits** - Watch Groq 429 errors
4. **Keep Sessions Short** - Restart browser between tasks if possible

---

## Final Assessment

| Metric | Score |
|:-------|:-----:|
| Core Logic | 9/10 |
| Verification | 8/10 |
| Error Handling | 7/10 |
| Web Search | 5/10 (captcha issue) |
| **Overall Readiness** | **7.5/10** |

> **Verdict:** System is ready for benchmark with known web search limitation. Consider adding search API for production use.
