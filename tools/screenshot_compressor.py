"""
Screenshot Compressor - Hybrid Architecture Component
Reduces screenshot size by 10x: 3-5MB → 200-300KB
Uses PIL for resizing and JPEG compression.
"""

from io import BytesIO
import base64
from typing import Tuple, Optional
import logging

logger = logging.getLogger(__name__)

# Try to import PIL, provide fallback if not available
try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    logger.warning("PIL not available - screenshot compression disabled")


class ScreenshotCompressor:
    """
    Compresses screenshots for efficient transmission.
    
    Before: 3-5MB PNG (full resolution, lossless)
    After:  200-300KB JPEG (1280x720, 70% quality)
    
    Impact: 10x bandwidth reduction, 10x faster transmission
    """
    
    # Default compression settings (from Open Computer Use)
    DEFAULT_MAX_WIDTH = 1280
    DEFAULT_MAX_HEIGHT = 720
    DEFAULT_QUALITY = 70
    
    @staticmethod
    def compress(
        base64_img: str,
        max_width: int = DEFAULT_MAX_WIDTH,
        max_height: int = DEFAULT_MAX_HEIGHT,
        quality: int = DEFAULT_QUALITY
    ) -> str:
        """
        Compress a base64-encoded image.
        
        Args:
            base64_img: Base64-encoded image (PNG or JPEG)
            max_width: Maximum output width (default 1280)
            max_height: Maximum output height (default 720)
            quality: JPEG quality 1-100 (default 70)
            
        Returns:
            Compressed base64-encoded JPEG image
        """
        if not PIL_AVAILABLE:
            logger.warning("PIL not available, returning original image")
            return base64_img
            
        try:
            # Step 1: Decode base64 to bytes
            # Handle both with and without data URI prefix
            if "," in base64_img:
                base64_img = base64_img.split(",")[1]
            
            img_bytes = base64.b64decode(base64_img)
            original_size = len(img_bytes)
            
            # Step 2: Open image with PIL
            img = Image.open(BytesIO(img_bytes))
            original_dimensions = img.size
            
            # Step 3: Resize if larger than max dimensions
            # Use LANCZOS for high-quality downscaling
            if img.width > max_width or img.height > max_height:
                img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
            
            # Step 4: Convert to RGB (JPEG doesn't support transparency)
            if img.mode in ("RGBA", "LA", "P"):
                # Create white background
                background = Image.new("RGB", img.size, (255, 255, 255))
                # Paste image using alpha channel as mask
                if img.mode == "P":
                    img = img.convert("RGBA")
                background.paste(img, mask=img.split()[-1] if len(img.split()) > 3 else None)
                img = background
            elif img.mode != "RGB":
                img = img.convert("RGB")
            
            # Step 5: Compress to JPEG
            output_buffer = BytesIO()
            img.save(output_buffer, format="JPEG", quality=quality, optimize=True)
            
            # Step 6: Re-encode to base64
            compressed_bytes = output_buffer.getvalue()
            compressed_b64 = base64.b64encode(compressed_bytes).decode("utf-8")
            
            # Log compression stats
            compressed_size = len(compressed_bytes)
            ratio = original_size / compressed_size if compressed_size > 0 else 0
            logger.debug(
                f"Screenshot compressed: {original_dimensions} → {img.size}, "
                f"{original_size:,}B → {compressed_size:,}B ({ratio:.1f}x reduction)"
            )
            
            return compressed_b64
            
        except Exception as e:
            logger.error(f"Screenshot compression failed: {e}")
            return base64_img  # Return original on error
    
    @staticmethod
    def get_stats(base64_img: str) -> dict:
        """
        Get image statistics without compressing.
        
        Returns:
            Dict with width, height, size_bytes, format
        """
        if not PIL_AVAILABLE:
            return {"error": "PIL not available"}
            
        try:
            if "," in base64_img:
                base64_img = base64_img.split(",")[1]
            
            img_bytes = base64.b64decode(base64_img)
            img = Image.open(BytesIO(img_bytes))
            
            return {
                "width": img.width,
                "height": img.height,
                "size_bytes": len(img_bytes),
                "format": img.format,
                "mode": img.mode
            }
        except Exception as e:
            return {"error": str(e)}
    
    @staticmethod
    def should_compress(base64_img: str, threshold_kb: int = 500) -> bool:
        """
        Determine if an image should be compressed based on size.
        
        Args:
            base64_img: Base64-encoded image
            threshold_kb: Only compress if larger than this (default 500KB)
            
        Returns:
            True if image should be compressed
        """
        try:
            if "," in base64_img:
                base64_img = base64_img.split(",")[1]
            
            # Base64 is ~33% larger than binary
            size_bytes = len(base64.b64decode(base64_img))
            size_kb = size_bytes / 1024
            
            return size_kb > threshold_kb
        except:
            return True  # Compress on error (safer default)


# Convenience function for quick compression
def compress_screenshot(base64_img: str, quality: int = 70) -> str:
    """Quick compress using default settings."""
    return ScreenshotCompressor.compress(base64_img, quality=quality)
