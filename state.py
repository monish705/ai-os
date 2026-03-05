from simple_tools import screenshot, ocr

def get_state():
    """Captures the current screen state (screenshot + OCR)."""
    img_path = screenshot()
    text = ocr(img_path)

    return {
        "screen_text": text[:4000] # Limit context size
    }
