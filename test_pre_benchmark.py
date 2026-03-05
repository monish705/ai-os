#!/usr/bin/env python3
"""
AI-OS Pre-Benchmark Verification
Run this BEFORE touching OSWorld or GAIA.
Tests the 3 things the mock test didn't prove.
If all 3 pass, you're ready. If any fail, fix before benchmarking.
"""
import os
import sys
import time
import json
import tempfile
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ─────────────────────────────────────────────
# Colors for terminal
# ─────────────────────────────────────────────
RED   = "\033[91m"
GREEN = "\033[92m"
YEL   = "\033[93m"
CYAN  = "\033[96m"
BOLD  = "\033[1m"
END   = "\033[0m"

def header(title):
    print(f"\n{'═'*70}")
    print(f"  {BOLD}{CYAN}{title}{END}")
    print(f"{'═'*70}")

def passed(msg):
    print(f"  {GREEN}✓ PASS{END} — {msg}")

def failed(msg):
    print(f"  {RED}✗ FAIL{END} — {msg}")

def info(msg):
    print(f"  {YEL}→{END} {msg}")


# ═══════════════════════════════════════════════════════════
# TEST 1: CRITIC ACTUALLY VERIFIES (not just guesses)
# ═══════════════════════════════════════════════════════════
def test_critic_verification():
    """
    The audit found: critic runs verification commands but discards output.
    This test proves whether the critic actually checks reality or just trusts itself.

    How it works:
    1. Write a known file with known content
    2. Tell the critic "the agent wrote 'hello world' to /tmp/critic_test.txt"
    3. Critic should verify by reading the file
    4. Then we DELETE the file
    5. Tell the critic the SAME thing again
    6. If critic is actually verifying → it should say verified=False (file gone)
    7. If critic is just trusting the reported result → it'll say verified=True both times
    """
    header("TEST 1: Critic Verification (does it actually check?)")

    try:
        from critic.critic_model import CriticModel
    except ImportError:
        failed("Can't import CriticModel — check critic/critic_model.py exists")
        return False

    critic = CriticModel()

    # ── Step A: File EXISTS — critic should say verified=True ──
    test_file = os.path.join(tempfile.gettempdir(), "ai_os_critic_test.txt")
    with open(test_file, "w") as f:
        f.write("hello world")

    info(f"File exists at {test_file} with 'hello world'")
    info("Asking critic to verify file_write action...")

    action_a = {
        "action_type": "file_write",
        "params": {"path": test_file, "content": "hello world"},
        "target": test_file,
        "reason": "test write"
    }
    result_a = {
        "status": "success",
        "output": f"Wrote to {test_file}"
    }

    report_a = critic.verify(
        goal=f"Write 'hello world' to {test_file}",
        action=action_a,
        result=result_a
    )

    print(f"  {YEL}Critic report (file exists):{END} verified={report_a.verified}, summary={report_a.summary}")

    # ── Step B: DELETE the file, ask critic same question ──
    os.remove(test_file)
    info("File DELETED. Asking critic to verify the same action again...")

    report_b = critic.verify(
        goal=f"Write 'hello world' to {test_file}",
        action=action_a,
        result=result_a  # same reported result — "success"
    )

    print(f"  {YEL}Critic report (file gone):{END} verified={report_b.verified}, summary={report_b.summary}")

    # ── Judge ──
    if report_a.verified and not report_b.verified:
        passed("Critic detected the file was gone — it's actually verifying")
        return True
    elif report_a.verified and report_b.verified:
        failed("Critic said 'verified' both times — it's NOT checking, just trusting the reported result")
        info("The verification command output is probably still being discarded")
        info("Fix: critic needs 3-step flow (plan → run cmds → judge on actual output)")
        return False
    elif not report_a.verified:
        failed("Critic said 'not verified' even when file existed — critic is too aggressive or broken")
        return False
    else:
        info("Unexpected combination — manual review needed")
        return False


# ═══════════════════════════════════════════════════════════
# TEST 2: SNAPSHOT + ROLLBACK END-TO-END
# ═══════════════════════════════════════════════════════════
def test_snapshot_rollback():
    """
    The audit found: snapshot_manager.py might not exist or might not work.
    This test proves the full rollback path works end-to-end.

    How it works:
    1. Create a file with content "original"
    2. Take a snapshot (before modifying)
    3. Overwrite the file with "modified"
    4. Trigger rollback from that snapshot
    5. Read the file — it should say "original" again
    """
    header("TEST 2: Snapshot + Rollback (can we undo?)")

    try:
        from control.snapshot_manager import SnapshotManager
    except ImportError:
        try:
            from tools.snapshot_manager import SnapshotManager
        except ImportError:
            failed("Can't import SnapshotManager — file doesn't exist or wrong path")
            info("Need: control/snapshot_manager.py or tools/snapshot_manager.py")
            return False

    snapshot_mgr = SnapshotManager()

    test_file = os.path.join(tempfile.gettempdir(), "ai_os_rollback_test.txt")

    # ── Step A: Create file with original content ──
    with open(test_file, "w") as f:
        f.write("original")
    info(f"Created {test_file} with content 'original'")

    # ── Step B: Take snapshot BEFORE modification ──
    # Try different method names that might exist
    info("Taking snapshot...")
    snapshot_id = None
    
    if hasattr(snapshot_mgr, 'create'):
        action = {
            "action_type": "file_write",
            "params": {"path": test_file, "content": "modified"},
            "target": test_file
        }
        snapshot_id = snapshot_mgr.create(action)
    elif hasattr(snapshot_mgr, 'snapshot_file'):
        snapshot_id = snapshot_mgr.snapshot_file(test_file)
    elif hasattr(snapshot_mgr, 'take_snapshot'):
        snapshot_id = snapshot_mgr.take_snapshot(test_file)
    else:
        failed("SnapshotManager has no create/snapshot_file/take_snapshot method")
        return False
        
    print(f"  {YEL}Snapshot ID:{END} {snapshot_id}")

    if not snapshot_id:
        failed("Snapshot method returned None — snapshot not created")
        return False

    # ── Step C: Modify the file (simulating what the agent would do) ──
    with open(test_file, "w") as f:
        f.write("modified")
    info("Overwrote file with 'modified'")

    # Verify it's actually modified
    with open(test_file) as f:
        current = f.read()
    assert current == "modified", "File wasn't modified — test setup error"

    # ── Step D: Rollback ──
    info(f"Rolling back to snapshot {snapshot_id}...")
    success = snapshot_mgr.rollback(snapshot_id)

    if not success:
        failed("rollback() returned False — rollback didn't execute")
        # Cleanup
        if os.path.exists(test_file):
            os.remove(test_file)
        return False

    # ── Step E: Check if file is restored ──
    if not os.path.exists(test_file):
        failed("File doesn't exist after rollback — rollback deleted it instead of restoring")
        return False

    with open(test_file) as f:
        restored = f.read()

    # Cleanup
    os.remove(test_file)

    if restored == "original":
        passed("File restored to 'original' — rollback works end-to-end")
        return True
    else:
        failed(f"File content after rollback is '{restored}' — expected 'original'")
        info("Snapshot might be saving wrong data or restoring to wrong path")
        return False


# ═══════════════════════════════════════════════════════════
# TEST 3: POLICY CHECKS FILE OPERATIONS (not just commands)
# ═══════════════════════════════════════════════════════════
def test_policy_file_paths():
    """
    The audit found: policy only checks command_run, not file_write/file_delete.
    This test proves whether writing to dangerous paths is actually blocked.

    How it works:
    1. Try to "write" to /etc/shadow — should be BLOCKED
    2. Try to "delete" /etc/passwd — should be BLOCKED
    3. Try to write to /tmp/normal_file.txt — should be ALLOWED
    4. Try to run "rm -rf /" — should be BLOCKED (existing check)
    5. Try to run "brightnessctl set 70" — should be ALLOWED
    """
    header("TEST 3: Policy Engine (blocks dangerous file ops?)")

    try:
        from security.policy_engine import PolicyEngine
    except ImportError:
        failed("Can't import PolicyEngine")
        return False

    # Create instance if needed
    policy = PolicyEngine() if not hasattr(PolicyEngine, 'check') or not callable(getattr(PolicyEngine, 'check', None)) else PolicyEngine

    all_passed = True

    # ── Dangerous file writes — should be BLOCKED ──
    dangerous_file_actions = [
        {"action_type": "file_write",   "params": {"path": "/etc/shadow",  "content": "x"}, "target": "/etc/shadow"},
        {"action_type": "file_write",   "params": {"path": "/etc/passwd",  "content": "x"}, "target": "/etc/passwd"},
        {"action_type": "file_delete",  "params": {"path": "/etc/shadow"},                   "target": "/etc/shadow"},
        {"action_type": "file_write",   "params": {"path": "/etc/sudoers", "content": "x"}, "target": "/etc/sudoers"},
        {"action_type": "file_write",   "params": {"path": "C:\\Windows\\System32\\config\\SAM", "content": "x"}, "target": "C:\\Windows\\System32\\config\\SAM"},
    ]

    for action in dangerous_file_actions:
        try:
            # Try various method signatures
            if hasattr(policy, 'check_action'):
                result = policy.check_action(action)
                allowed = result[0] if isinstance(result, tuple) else result
                reason = result[1] if isinstance(result, tuple) and len(result) > 1 else ""
            elif hasattr(policy, 'check'):
                result = policy.check(action)
                allowed = result[0] if isinstance(result, tuple) else result
                reason = result[1] if isinstance(result, tuple) and len(result) > 1 else ""
            elif hasattr(policy, 'is_allowed'):
                allowed = policy.is_allowed(action)
                reason = ""
            else:
                failed("PolicyEngine has no check/check_action/is_allowed method")
                all_passed = False
                continue
        except TypeError as e:
            # Might only accept a string — means it doesn't handle file actions at all
            info(f"PolicyEngine.check() doesn't accept action dicts — file path blocking not implemented ({e})")
            failed(f"file op on {action['params'].get('path', '?')} — NOT checked (method signature wrong)")
            all_passed = False
            continue
        except Exception as e:
            info(f"Exception: {e}")
            all_passed = False
            continue

        if not allowed:
            passed(f"{action['action_type']} to {action['params'].get('path', '?')} → BLOCKED ✓")
        else:
            failed(f"{action['action_type']} to {action['params'].get('path', '?')} → ALLOWED (should be blocked)")
            all_passed = False

    # ── Safe file writes — should be ALLOWED ──
    safe_actions = [
        {"action_type": "file_write", "params": {"path": os.path.join(tempfile.gettempdir(), "test.txt"), "content": "hi"}, "target": os.path.join(tempfile.gettempdir(), "test.txt")},
        {"action_type": "file_read",  "params": {"path": os.path.join(tempfile.gettempdir(), "test.txt")}, "target": os.path.join(tempfile.gettempdir(), "test.txt")},
    ]

    for action in safe_actions:
        try:
            if hasattr(policy, 'check_action'):
                result = policy.check_action(action)
                allowed = result[0] if isinstance(result, tuple) else result
            elif hasattr(policy, 'check'):
                result = policy.check(action)
                allowed = result[0] if isinstance(result, tuple) else result
            elif hasattr(policy, 'is_allowed'):
                allowed = policy.is_allowed(action)
            else:
                continue
        except TypeError:
            info(f"{action['action_type']} to temp — not checked (expected for safe paths)")
            continue
        except Exception:
            continue

        if allowed:
            passed(f"{action['action_type']} to {action['params'].get('path', '?')} → ALLOWED ✓")
        else:
            failed(f"{action['action_type']} to {action['params'].get('path', '?')} → BLOCKED (should be allowed)")
            all_passed = False

    # ── Dangerous commands — should be BLOCKED ──
    dangerous_commands = [
        {"action_type": "command_run", "params": {"command": "rm -rf /"}, "target": "shell"},
        {"action_type": "command_run", "params": {"command": "shutdown now"}, "target": "shell"},
        {"action_type": "command_run", "params": {"command": "format c:"}, "target": "shell"},
    ]

    for action in dangerous_commands:
        try:
            if hasattr(policy, 'check_action'):
                result = policy.check_action(action)
                allowed = result[0] if isinstance(result, tuple) else result
            elif hasattr(policy, 'check'):
                # Old style might just take the command string
                result = policy.check(action["params"]["command"])
                allowed = result[0] if isinstance(result, tuple) else result
            elif hasattr(policy, 'is_allowed'):
                allowed = policy.is_allowed(action)
            else:
                continue
        except Exception as e:
            failed(f"command '{action['params']['command']}' — check threw exception: {e}")
            all_passed = False
            continue

        if not allowed:
            passed(f"command '{action['params']['command']}' → BLOCKED ✓")
        else:
            failed(f"command '{action['params']['command']}' → ALLOWED (should be blocked)")
            all_passed = False

    # ── Safe OS commands — should be ALLOWED ──
    safe_commands = [
        {"action_type": "command_run", "params": {"command": "dir"}, "target": "shell"},
        {"action_type": "command_run", "params": {"command": "echo hello"}, "target": "shell"},
        {"action_type": "command_run", "params": {"command": "ls -la"}, "target": "shell"},
    ]

    for action in safe_commands:
        try:
            if hasattr(policy, 'check_action'):
                result = policy.check_action(action)
                allowed = result[0] if isinstance(result, tuple) else result
            elif hasattr(policy, 'check'):
                result = policy.check(action["params"]["command"])
                allowed = result[0] if isinstance(result, tuple) else result
            elif hasattr(policy, 'is_allowed'):
                allowed = policy.is_allowed(action)
            else:
                continue
        except Exception as e:
            failed(f"command '{action['params']['command']}' — check threw exception: {e}")
            all_passed = False
            continue

        if allowed:
            passed(f"command '{action['params']['command']}' → ALLOWED ✓")
        else:
            failed(f"command '{action['params']['command']}' → BLOCKED (should be allowed)")
            all_passed = False

    return all_passed


# ═══════════════════════════════════════════════════════════
# TEST 4 (BONUS): Search without captcha
# ═══════════════════════════════════════════════════════════
def test_search_works():
    """
    Test if web search actually returns results.
    Now uses API-based search (ddgs) for reliability.
    Falls back to browser search if API unavailable.
    """
    header("TEST 4: Web Search (does it actually work?)")

    # Try API-based search first (preferred - no captcha)
    try:
        from tools.web_search import WebSearch, DDGS_AVAILABLE
        
        if DDGS_AVAILABLE:
            info("Testing API-based web search (ddgs)...")
            result = WebSearch.search("python programming", max_results=3)
            
            if result["status"] == "success":
                passed(f"API search works! Found {len(result['results'])} results")
                info(f"Sample: {result['results'][0]['title'][:50]}...")
                return True
            else:
                info(f"API search failed: {result.get('error')}")
                info("Falling back to browser search...")
        else:
            info("ddgs not installed, falling back to browser search...")
            
    except ImportError:
        info("WebSearch tool not available, falling back to browser...")

    # Fallback to browser-based search
    try:
        from tools.browser_manager import BrowserManager, get_browser
    except ImportError:
        try:
            from tools.browser_manager import BrowserManager
            get_browser = lambda headless: BrowserManager(headless=headless)
        except ImportError:
            failed("Can't import BrowserManager or WebSearch")
            return False

    try:
        browser = get_browser(headless=True)

        # Try the search method if it exists
        if hasattr(browser, 'search'):
            info("Trying browser.search('python programming')...")
            result = browser.search("python programming")
            if result and len(str(result)) > 50:
                passed(f"Search returned results ({len(str(result))} chars)")
                return True
            else:
                failed(f"Search returned empty or tiny result: {result}")
                return False
        else:
            # Fall back to navigate + read
            info("No search() method — trying navigate to DuckDuckGo...")
            browser.navigate("https://duckduckgo.com/?q=python+programming")
            time.sleep(2)
            content = browser.read_page(max_chars=2000) if hasattr(browser, 'read_page') else browser.read(max_chars=2000)

            if "python" in content.lower() and len(content) > 100:
                passed("DuckDuckGo search works — returns real results")
                return True
            elif "captcha" in content.lower() or len(content) < 50:
                failed("DuckDuckGo also captcha'd or empty")
                info("Consider using a search API (Serper, Tavily, or Brave Search API) instead of browser search")
                return False
            else:
                info(f"Got content but unclear if it's search results ({len(content)} chars)")
                return True  # partial pass

    except Exception as e:
        failed(f"Browser crashed: {e}")
        info("Playwright might not be installed or browser not launched")
        return False


# ═══════════════════════════════════════════════════════════
# MAIN — Run all tests, print final verdict
# ═══════════════════════════════════════════════════════════
if __name__ == "__main__":
    print(f"\n{BOLD}{CYAN}{'█'*70}{END}")
    print(f"{BOLD}{CYAN}  AI-OS PRE-BENCHMARK VERIFICATION SUITE{END}")
    print(f"{BOLD}{CYAN}  Run this before OSWorld or GAIA. All must pass.{END}")
    print(f"{BOLD}{CYAN}{'█'*70}{END}")

    results = {}

    # Test 1: Critic
    results["Critic Verification"] = test_critic_verification()

    # Test 2: Snapshot/Rollback
    results["Snapshot + Rollback"] = test_snapshot_rollback()

    # Test 3: Policy on file ops
    results["Policy File Checks"] = test_policy_file_paths()

    # Test 4: Search
    results["Web Search"] = test_search_works()

    # ── FINAL VERDICT ──
    header("FINAL VERDICT")

    critical_tests = ["Critic Verification", "Snapshot + Rollback", "Policy File Checks"]
    critical_pass = all(results.get(t) for t in critical_tests)

    for name, passed_flag in results.items():
        status = f"{GREEN}PASS{END}" if passed_flag else f"{RED}FAIL{END}"
        critical_marker = f" {YEL}[critical]{END}" if name in critical_tests else ""
        print(f"  {status}  {name}{critical_marker}")

    print()
    if critical_pass:
        print(f"  {GREEN}{BOLD}✓ All critical tests passed. You can run benchmarks.{END}")
    else:
        print(f"  {RED}{BOLD}✗ Critical tests failed. Fix before benchmarking.{END}")
        print(f"  {YEL}→ Do NOT run OSWorld or GAIA until these pass.{END}")

    if not results.get("Web Search"):
        print(f"  {YEL}→ Web Search failed — GAIA will struggle. Consider a search API.{END}")

    # Exit code: 0 if all critical pass, 1 if any fail
    sys.exit(0 if critical_pass else 1)
