"""
Snapshot & Rollback System

Captures state before actions, allows rollback if critic says to.

DESIGN:
- Snapshot files before write/edit/delete
- Snapshot package state before install
- Snapshot service state before start/stop
- Rollback restores previous state
"""
import os
import shutil
import json
import subprocess
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path


class SnapshotManager:
    """Manages snapshots and rollbacks for safe execution"""
    
    def __init__(self, workspace_dir: str = "workspace/snapshots"):
        """
        Initialize snapshot manager.
        
        Args:
            workspace_dir: Directory to store snapshots
        """
        self.workspace_dir = workspace_dir
        Path(workspace_dir).mkdir(parents=True, exist_ok=True)
        self.snapshots = {}  # snapshot_id -> snapshot_data
        print(f"[SNAPSHOT] Initialized with workspace: {workspace_dir}")
    
    def snapshot_file(self, filepath: str) -> str:
        """
        Backup a file before modification.
        
        Args:
            filepath: Path to file to snapshot
            
        Returns:
            snapshot_id: Unique identifier for this snapshot
        """
        snapshot_id = f"file_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        
        if not os.path.exists(filepath):
            # File doesn't exist yet - record this
            self.snapshots[snapshot_id] = {
                "type": "file",
                "path": filepath,
                "existed": False,
                "timestamp": datetime.now().isoformat()
            }
            print(f"[SNAPSHOT] {snapshot_id}: File will be created: {filepath}")
        else:
            # Backup existing file
            backup_path = os.path.join(self.workspace_dir, snapshot_id)
            try:
                shutil.copy2(filepath, backup_path)
                self.snapshots[snapshot_id] = {
                    "type": "file",
                    "path": filepath,
                    "existed": True,
                    "backup_path": backup_path,
                    "timestamp": datetime.now().isoformat()
                }
                print(f"[SNAPSHOT] {snapshot_id}: Backed up {filepath}")
            except Exception as e:
                print(f"[SNAPSHOT] Failed to backup {filepath}: {e}")
                return None
        
        return snapshot_id
    
    def snapshot_packages(self) -> str:
        """
        Record currently installed packages.
        
        Returns:
            snapshot_id: Unique identifier for this snapshot
        """
        snapshot_id = f"pkg_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        
        try:
            # Get list of installed packages
            result = subprocess.run(
                "dpkg --get-selections | grep -v deinstall",
                shell=True, capture_output=True, text=True, timeout=30
            )
            
            snapshot_file = os.path.join(self.workspace_dir, f"{snapshot_id}.txt")
            with open(snapshot_file, 'w') as f:
                f.write(result.stdout)
            
            self.snapshots[snapshot_id] = {
                "type": "packages",
                "snapshot_file": snapshot_file,
                "timestamp": datetime.now().isoformat()
            }
            
            print(f"[SNAPSHOT] {snapshot_id}: Recorded package state")
            return snapshot_id
        except Exception as e:
            print(f"[SNAPSHOT] Failed to snapshot packages: {e}")
            return None
    
    def snapshot_service(self, service_name: str) -> str:
        """
        Record service state before start/stop.
        
        Args:
            service_name: Name of service to snapshot
            
        Returns:
            snapshot_id: Unique identifier for this snapshot
        """
        snapshot_id = f"svc_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        
        try:
            # Get service status
            result = subprocess.run(
                f"systemctl is-active {service_name}",
                shell=True, capture_output=True, text=True, timeout=10
            )
            
            was_active = result.returncode == 0
            
            self.snapshots[snapshot_id] = {
                "type": "service",
                "service": service_name,
                "was_active": was_active,
                "timestamp": datetime.now().isoformat()
            }
            
            status = "active" if was_active else "inactive"
            print(f"[SNAPSHOT] {snapshot_id}: Service {service_name} was {status}")
            return snapshot_id
        except Exception as e:
            print(f"[SNAPSHOT] Failed to snapshot service {service_name}: {e}")
            return None
    
    def rollback(self, snapshot_id: str) -> bool:
        """
        Rollback to a snapshot.
        
        Args:
            snapshot_id: ID of snapshot to rollback to
            
        Returns:
            bool: True if rollback succeeded
        """
        if snapshot_id not in self.snapshots:
            print(f"[SNAPSHOT] Unknown snapshot: {snapshot_id}")
            return False
        
        snapshot = self.snapshots[snapshot_id]
        
        try:
            if snapshot["type"] == "file":
                if snapshot["existed"]:
                    # Restore from backup
                    shutil.copy2(snapshot["backup_path"], snapshot["path"])
                    print(f"[SNAPSHOT] ↩️ Restored {snapshot['path']}")
                else:
                    # Delete the file that was created
                    if os.path.exists(snapshot["path"]):
                        os.remove(snapshot["path"])
                        print(f"[SNAPSHOT] ↩️ Deleted {snapshot['path']}")
                return True
            
            elif snapshot["type"] == "service":
                # Restore service state
                service = snapshot["service"]
                if snapshot["was_active"]:
                    subprocess.run(f"systemctl start {service}", shell=True, timeout=30)
                    print(f"[SNAPSHOT] ↩️ Started service {service}")
                else:
                    subprocess.run(f"systemctl stop {service}", shell=True, timeout=30)
                    print(f"[SNAPSHOT] ↩️ Stopped service {service}")
                return True
            
            elif snapshot["type"] == "packages":
                # Package rollback is complex - just log for now
                print(f"[SNAPSHOT] ⚠️ Package rollback not fully implemented")
                return False
            
        except Exception as e:
            print(f"[SNAPSHOT] ❌ Rollback failed: {e}")
            return False
        
        return False
    
    def cleanup_old_snapshots(self, max_age_hours: int = 24):
        """
        Clean up old snapshots.
        
        Args:
            max_age_hours: Maximum age of snapshots to keep
        """
        from datetime import timedelta
        
        cutoff = datetime.now() - timedelta(hours=max_age_hours)
        to_delete = []
        
        for snapshot_id, snapshot in self.snapshots.items():
            timestamp = datetime.fromisoformat(snapshot["timestamp"])
            if timestamp < cutoff:
                to_delete.append(snapshot_id)
                
                # Delete backup file if exists
                if snapshot.get("backup_path") and os.path.exists(snapshot["backup_path"]):
                    os.remove(snapshot["backup_path"])
        
        for snapshot_id in to_delete:
            del self.snapshots[snapshot_id]
        
        if to_delete:
            print(f"[SNAPSHOT] Cleaned up {len(to_delete)} old snapshots")


# ============================================================================
# TEST
# ============================================================================

if __name__ == "__main__":
    print("=" * 60)
    print("SNAPSHOT MANAGER TEST")
    print("=" * 60)
    
    mgr = SnapshotManager()
    
    # Test file snapshot
    test_file = "/tmp/snapshot_test.txt"
    with open(test_file, 'w') as f:
        f.write("original content")
    
    snapshot_id = mgr.snapshot_file(test_file)
    print(f"\nCreated snapshot: {snapshot_id}")
    
    # Modify file
    with open(test_file, 'w') as f:
        f.write("modified content")
    print("Modified file")
    
    # Rollback
    mgr.rollback(snapshot_id)
    
    # Verify
    with open(test_file, 'r') as f:
        content = f.read()
    print(f"After rollback: {content}")
    
    assert content == "original content", "Rollback failed!"
    print("✅ Rollback test passed")
