import os
import sys
import logging
import win32com.client
import pythoncom

logger = logging.getLogger(__name__)

class COMExecutor:
    def __init__(self):
        """Initialize COM executor"""
        pythoncom.CoInitialize()

    async def execute(self, code: str):
        """
        Execute python code that uses win32com
        
        Args:
            code: Python code string to execute
            
        Returns:
            Execution result dict
        """
        # Prepare safe namespace
        namespace = {
            "win32com": win32com.client,
            "os": os,
            "sys": sys,
            "__builtins__": __builtins__
        }
        
        try:
            # Execute the code
            exec(code, namespace)
            
            return {
                "success": True,
                "output": "COM execution successful",
                "error": None
            }
        except Exception as e:
            logger.error(f"COM Execution Error: {e}")
            return {
                "success": False,
                "output": None,
                "error": str(e)
            }
        finally:
            pythoncom.CoUninitialize()

if __name__ == "__main__":
    # Quick test for Word
    executor = COMExecutor()
    import asyncio
    
    test_code = """
try:
    word = win32com.client.GetActiveObject("Word.Application")
    doc = word.ActiveDocument
    print(f"Active document: {doc.Name}")
except Exception as e:
    print(f"Error accessing Word: {e}")
"""
    asyncio.run(executor.execute(test_code))
