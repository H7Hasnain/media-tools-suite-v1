#!/usr/bin/env python3
"""
High-Performance Image Background Remover & Enhancer
Uses rembg with Alpha Matting for professional edges and PIL for quality enhancement.
"""

import io
import os
import sys
from pathlib import Path

# Global session cache to make repeated removals much faster
_REMBG_SESSIONS = {}

def get_session(model_name):
    from rembg import new_session
    if model_name not in _REMBG_SESSIONS:
        _REMBG_SESSIONS[model_name] = new_session(model_name)
    return _REMBG_SESSIONS[model_name]

def enhance_image(img):
    """
    Enhances image quality: increases sharpess, contrast, and color slightly.
    """
    from PIL import ImageEnhance, ImageFilter
    # 1. Subtle Sharpening
    img = img.filter(ImageFilter.DETAIL)
    
    # 2. Increase Contrast (15% boost)
    enhancer = ImageEnhance.Contrast(img)
    img = enhancer.enhance(1.15)
    
    # 3. Increase Color/Saturation (10% boost for vibrancy)
    enhancer = ImageEnhance.Color(img)
    img = enhancer.enhance(1.1)
    
    # 4. Sharpness normalization
    enhancer = ImageEnhance.Sharpness(img)
    img = enhancer.enhance(1.3)
    
    return img

def remove_background(
    input_path: str,
    output_path: str | None = None,
    model: str = "isnet-general-use", # Switched to a more modern, higher-quality model
    enhance: bool = True
) -> str | None:
    """
    Remove background from image with professional alpha matting.
    """
    try:
        from rembg import remove
        from PIL import Image
    except ImportError:
        print("[ERROR] rembg not installed properly.", file=sys.stderr)
        return None

    if not os.path.isfile(input_path):
        return None

    if output_path is None:
        stem = Path(input_path).stem
        output_path = str(Path(input_path).parent / f"{stem}_nobg.png")

    try:
        # Load image
        img = Image.open(input_path)
        
        # Determine if we should use alpha matting for better edge quality
        # Alpha matting is slower but MUCH better for hair/fur
        use_alpha_matting = True 
        
        # Get cached session for speed
        session = get_session(model)

        # Remove background
        # We pass alpha_matting=True for "perfect" edges
        output_data = remove(
            img, 
            session=session,
            alpha_matting=use_alpha_matting,
            alpha_matting_foreground_threshold=240,
            alpha_matting_background_threshold=10,
            alpha_matting_erode_size=10,
            post_process_mask=True # Smooths the mask edges
        )
        
        # Enhance quality if requested
        if enhance:
            output_data = enhance_image(output_data)
            
        # Save output with high-quality settings
        output_data.save(output_path, "PNG", optimize=True)

        return output_path
    except Exception as e:
        print(f"[ERROR] background_remover: {e}", file=sys.stderr)
        # Fallback without alpha matting if it fails
        try:
             from rembg import remove
             img = Image.open(input_path)
             output_data = remove(img, session=get_session(model))
             if enhance: output_data = enhance_image(output_data)
             output_data.save(output_path, "PNG")
             return output_path
        except:
             return None

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("-o", "--output")
    parser.add_argument("-m", "--model", default="isnet-general-use")
    parser.add_argument("--no-enhance", action="store_false", dest="enhance")
    args = parser.parse_args()

    result = remove_background(args.input, args.output, args.model, args.enhance)
    if result: print(f"[OK] {result}")
    else: sys.exit(1)

if __name__ == "__main__":
    main()
