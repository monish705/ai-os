"""Layer 1 - Input Capture: Filesystem watcher via inotify"""
import inotify.adapters
import json
import time


class FileSystemWatcher:
    def __init__(self, watch_paths: list):
        self.i = inotify.adapters.InotifyTrees(watch_paths)
        self.events = []

    def listen(self):
        """
        Yields events as they happen
        
        Yields:
            dict with type, path, timestamp
        """
        for event in self.i.event_gen(yield_nones=False):
            _, type_flags, watch_path, filename = event
            
            self.events.append({
                "type": type_flags,  # CREATE, MODIFY, DELETE, etc.
                "path": f"{watch_path}/{filename}",
                "timestamp": time.time()
            })
            
            yield self.events[-1]
