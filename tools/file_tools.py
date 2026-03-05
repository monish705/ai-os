"""
Direct File Tools - Hybrid Architecture Component
File operations that bypass the terminal for reliability.

Why bypass terminal?
- No shell escaping issues (quotes, $, backslashes)
- Atomic operations (succeed fully or fail cleanly)
- Faster (no terminal session overhead)
- Better error messages (Python exceptions vs bash errors)

Impact: More reliable file operations, especially for code editing.
"""

import os
import shutil
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime

logger = logging.getLogger(__name__)


class FileTools:
    """
    Direct file operations without terminal.
    
    All methods return a consistent dict with:
    - success: bool
    - Additional fields on success
    - error: str on failure
    """
    
    @staticmethod
    def read(filepath: str, encoding: str = "utf-8") -> Dict[str, Any]:
        """
        Read file contents.
        
        Args:
            filepath: Absolute path to file
            encoding: Text encoding (default utf-8)
            
        Returns:
            {success: True, content: str, size: int, encoding: str} or
            {success: False, error: str}
        """
        try:
            path = Path(filepath)
            
            if not path.exists():
                return {"success": False, "error": f"File not found: {filepath}"}
            
            if not path.is_file():
                return {"success": False, "error": f"Not a file: {filepath}"}
            
            with open(path, "r", encoding=encoding) as f:
                content = f.read()
            
            return {
                "success": True,
                "content": content,
                "size": len(content),
                "encoding": encoding,
                "path": str(path.absolute())
            }
            
        except UnicodeDecodeError:
            # Try binary read for non-text files
            try:
                with open(filepath, "rb") as f:
                    content = f.read()
                return {
                    "success": True,
                    "content_base64": content.hex(),  # Return as hex for binary
                    "size": len(content),
                    "encoding": "binary",
                    "path": filepath
                }
            except Exception as e:
                return {"success": False, "error": f"Binary read failed: {e}"}
                
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def write(
        filepath: str,
        content: str,
        encoding: str = "utf-8",
        create_dirs: bool = True
    ) -> Dict[str, Any]:
        """
        Write content to file (creates or overwrites).
        
        Args:
            filepath: Absolute path to file
            content: String content to write
            encoding: Text encoding (default utf-8)
            create_dirs: Create parent directories if needed
            
        Returns:
            {success: True, path: str, size: int} or
            {success: False, error: str}
        """
        try:
            path = Path(filepath)
            
            # Create parent directories if needed
            if create_dirs:
                path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(path, "w", encoding=encoding) as f:
                f.write(content)
            
            return {
                "success": True,
                "path": str(path.absolute()),
                "size": len(content),
                "lines": content.count("\n") + 1
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def edit(
        filepath: str,
        find: str,
        replace: str,
        count: int = -1
    ) -> Dict[str, Any]:
        """
        Find and replace text in file.
        
        Args:
            filepath: Absolute path to file
            find: Text pattern to find
            replace: Replacement text
            count: Max replacements (-1 = all)
            
        Returns:
            {success: True, changes: int, path: str} or
            {success: False, error: str}
        """
        try:
            path = Path(filepath)
            
            if not path.exists():
                return {"success": False, "error": f"File not found: {filepath}"}
            
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            
            # Check if pattern exists
            occurrences = content.count(find)
            if occurrences == 0:
                return {
                    "success": False,
                    "error": f"Pattern not found in {filepath}",
                    "pattern": find[:100] + "..." if len(find) > 100 else find
                }
            
            # Perform replacement
            if count == -1:
                new_content = content.replace(find, replace)
                changes = occurrences
            else:
                new_content = content.replace(find, replace, count)
                changes = min(count, occurrences)
            
            # Write back
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_content)
            
            return {
                "success": True,
                "changes": changes,
                "path": str(path.absolute())
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def append(
        filepath: str,
        content: str,
        encoding: str = "utf-8"
    ) -> Dict[str, Any]:
        """
        Append content to end of file.
        
        Args:
            filepath: Absolute path to file
            content: Content to append
            encoding: Text encoding
            
        Returns:
            {success: True, path: str, appended: int} or
            {success: False, error: str}
        """
        try:
            path = Path(filepath)
            path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(path, "a", encoding=encoding) as f:
                f.write(content)
            
            return {
                "success": True,
                "path": str(path.absolute()),
                "appended": len(content)
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def delete(filepath: str) -> Dict[str, Any]:
        """
        Delete a file.
        
        Args:
            filepath: Absolute path to file
            
        Returns:
            {success: True, deleted: str} or
            {success: False, error: str}
        """
        try:
            path = Path(filepath)
            
            if not path.exists():
                return {"success": False, "error": f"File not found: {filepath}"}
            
            if path.is_dir():
                return {"success": False, "error": f"Is a directory, use delete_dir: {filepath}"}
            
            os.remove(path)
            
            return {
                "success": True,
                "deleted": str(path.absolute())
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def exists(filepath: str) -> Dict[str, Any]:
        """
        Check if file exists and get info.
        
        Args:
            filepath: Absolute path to check
            
        Returns:
            {exists: bool, type: str, size: int, modified: str} or
            {exists: False}
        """
        try:
            path = Path(filepath)
            
            if not path.exists():
                return {"exists": False}
            
            stat = path.stat()
            
            return {
                "exists": True,
                "type": "directory" if path.is_dir() else "file",
                "size": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "path": str(path.absolute())
            }
            
        except Exception as e:
            return {"exists": False, "error": str(e)}
    
    @staticmethod
    def list_dir(
        dirpath: str,
        recursive: bool = False,
        pattern: str = "*"
    ) -> Dict[str, Any]:
        """
        List directory contents.
        
        Args:
            dirpath: Absolute path to directory
            recursive: Include subdirectories
            pattern: Glob pattern (default: all files)
            
        Returns:
            {success: True, files: list, dirs: list, count: int} or
            {success: False, error: str}
        """
        try:
            path = Path(dirpath)
            
            if not path.exists():
                return {"success": False, "error": f"Directory not found: {dirpath}"}
            
            if not path.is_dir():
                return {"success": False, "error": f"Not a directory: {dirpath}"}
            
            files = []
            dirs = []
            
            if recursive:
                items = path.rglob(pattern)
            else:
                items = path.glob(pattern)
            
            for item in items:
                entry = {
                    "name": item.name,
                    "path": str(item.absolute()),
                    "size": item.stat().st_size if item.is_file() else None
                }
                
                if item.is_dir():
                    dirs.append(entry)
                else:
                    files.append(entry)
            
            return {
                "success": True,
                "files": files[:100],  # Limit to avoid huge responses
                "dirs": dirs[:50],
                "total_files": len(files),
                "total_dirs": len(dirs),
                "truncated": len(files) > 100 or len(dirs) > 50
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def mkdir(dirpath: str, parents: bool = True) -> Dict[str, Any]:
        """
        Create directory (equivalent to mkdir -p).
        
        Args:
            dirpath: Absolute path to create
            parents: Create parent directories
            
        Returns:
            {success: True, path: str} or
            {success: False, error: str}
        """
        try:
            path = Path(dirpath)
            path.mkdir(parents=parents, exist_ok=True)
            
            return {
                "success": True,
                "path": str(path.absolute())
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def delete_dir(dirpath: str, recursive: bool = False) -> Dict[str, Any]:
        """
        Delete directory.
        
        Args:
            dirpath: Absolute path to directory
            recursive: Delete non-empty directories (dangerous!)
            
        Returns:
            {success: True, deleted: str} or
            {success: False, error: str}
        """
        try:
            path = Path(dirpath)
            
            if not path.exists():
                return {"success": False, "error": f"Directory not found: {dirpath}"}
            
            if not path.is_dir():
                return {"success": False, "error": f"Not a directory: {dirpath}"}
            
            if recursive:
                shutil.rmtree(path)
            else:
                os.rmdir(path)  # Only works on empty dirs
            
            return {
                "success": True,
                "deleted": str(path.absolute()),
                "recursive": recursive
            }
            
        except OSError as e:
            if "not empty" in str(e).lower():
                return {
                    "success": False,
                    "error": f"Directory not empty. Use recursive=True to delete anyway: {dirpath}"
                }
            return {"success": False, "error": str(e)}
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def copy(src: str, dst: str) -> Dict[str, Any]:
        """
        Copy file or directory.
        
        Args:
            src: Source path
            dst: Destination path
            
        Returns:
            {success: True, src: str, dst: str} or
            {success: False, error: str}
        """
        try:
            src_path = Path(src)
            dst_path = Path(dst)
            
            if not src_path.exists():
                return {"success": False, "error": f"Source not found: {src}"}
            
            # Create parent dirs for destination
            dst_path.parent.mkdir(parents=True, exist_ok=True)
            
            if src_path.is_dir():
                shutil.copytree(src_path, dst_path)
            else:
                shutil.copy2(src_path, dst_path)
            
            return {
                "success": True,
                "src": str(src_path.absolute()),
                "dst": str(dst_path.absolute())
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    @staticmethod
    def move(src: str, dst: str) -> Dict[str, Any]:
        """
        Move/rename file or directory.
        
        Args:
            src: Source path
            dst: Destination path
            
        Returns:
            {success: True, src: str, dst: str} or
            {success: False, error: str}
        """
        try:
            src_path = Path(src)
            dst_path = Path(dst)
            
            if not src_path.exists():
                return {"success": False, "error": f"Source not found: {src}"}
            
            # Create parent dirs for destination
            dst_path.parent.mkdir(parents=True, exist_ok=True)
            
            shutil.move(str(src_path), str(dst_path))
            
            return {
                "success": True,
                "src": str(src_path.absolute()),
                "dst": str(dst_path.absolute())
            }
            
        except Exception as e:
            return {"success": False, "error": str(e)}


# Convenience functions for quick access
def read_file(path: str) -> Dict[str, Any]:
    """Quick file read."""
    return FileTools.read(path)


def write_file(path: str, content: str) -> Dict[str, Any]:
    """Quick file write."""
    return FileTools.write(path, content)


def edit_file(path: str, find: str, replace: str) -> Dict[str, Any]:
    """Quick file edit."""
    return FileTools.edit(path, find, replace)
