import cv2
import numpy as np
import easyocr
import logging
import os
import base64
from io import BytesIO
from PIL import Image

logger = logging.getLogger(__name__)

class VisualReflex:
    """
    Local Vision Reflex Layer:
    - Fast OCR (EasyOCR)
    - Pattern Matching (OpenCV Template Matching)
    - Image Pre-processing (OpenCV Filters)
    """
    def __init__(self):
        # Initialize OCR (English only for speed, can be extended)
        # Note: First run will download model weights (~100MB)
        self.reader = easyocr.Reader(['en'], gpu=False) # CPU by default for stability
        self.templates_dir = os.path.join(os.getcwd(), "templates")
        if not os.path.exists(self.templates_dir):
            os.makedirs(self.templates_dir)

    def find_text(self, image_np, text_query, threshold=0.4):
        """Find text in image and return coordinates"""
        results = self.reader.readtext(image_np)
        found_boxes = []
        for (bbox, text, prob) in results:
            if text_query.lower() in text.lower() and prob >= threshold:
                # bbox is [[top_left], [top_right], [bottom_right], [bottom_left]]
                found_boxes.append({
                    "text": text,
                    "confidence": prob,
                    "bbox": bbox,
                    "center": [
                        int((bbox[0][0] + bbox[2][0]) / 2),
                        int((bbox[0][1] + bbox[2][1]) / 2)
                    ]
                })
        return found_boxes

    def find_pattern(self, image_np, template_name, threshold=0.8):
        """Find an icon/pattern using template matching"""
        template_path = os.path.join(self.templates_dir, template_name)
        if not os.path.exists(template_path):
            return {"error": f"Template {template_name} not found in {self.templates_dir}"}
        
        template = cv2.imread(template_path)
        if template is None:
            return {"error": f"Could not read template {template_name}"}

        # Template matching
        res = cv2.matchTemplate(image_np, template, cv2.TM_CCOEFF_NORMED)
        loc = np.where(res >= threshold)
        
        matches = []
        # Get width and height of template
        tw, th = template.shape[1], template.shape[0]

        for pt in zip(*loc[::-1]):
            matches.append({
                "top_left": [int(pt[0]), int(pt[1])],
                "center": [int(pt[0] + tw/2), int(pt[1] + th/2)],
                "confidence": float(res[pt[1], pt[0]])
            })
        
        # Sort by confidence
        matches = sorted(matches, key=lambda x: x["confidence"], reverse=True)
        return matches

    def preprocess(self, image_np, mode="ocr_optimized"):
        """Apply OpenCV filters to improve OCR/Matching"""
        if mode == "grayscale":
            return cv2.cvtColor(image_np, cv2.COLOR_BGR2GRAY)
        elif mode == "binary":
            gray = cv2.cvtColor(image_np, cv2.COLOR_BGR2GRAY)
            return cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
        elif mode == "sharp":
            kernel = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
            return cv2.filter2D(image_np, -1, kernel)
        return image_np

    def base64_to_cv2(self, b64_str):
        """Convert base64 screen capture to CV2/Numpy image"""
        img_data = base64.b64decode(b64_str)
        img_np = np.frombuffer(img_data, np.uint8)
        img = cv2.imdecode(img_np, cv2.IMREAD_COLOR)
        return img

    def get_reflex_report(self, image_np):
        """Return a simple list of all text seen on screen for the Brain"""
        results = self.reader.readtext(image_np)
        return [text for (bbox, text, prob) in results if prob > 0.2]

    async def get_semantic_description(self, image_b64, context=""):
        """Use a VLM to get a high-level semantic description of the screen"""
        from groq import AsyncGroq
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            return "Error: GROQ_API_KEY not found"
        
        client = AsyncGroq(api_key=api_key)
        prompt = f"""Describe the current state of this computer screen in detail. 
Focus on active windows, menus, and any actionable elements. 
Context: {context}"""
        
        try:
            # Note: Groq's vision model is typically llama-3.2-11b-vision-preview or similar
            # Using the scout model if available as per planner.py patterns
            model = "llama-3.2-11b-vision-preview" 
            
            completion = await client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}"}}
                        ]
                    }
                ],
                max_tokens=512
            )
            return completion.choices[0].message.content
        except Exception as e:
            return f"VLM Perception Error: {str(e)}"
