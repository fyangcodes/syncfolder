#!/usr/bin/env python3
"""
Icon Creator Helper Script

Converts PNG/JPG images to .ico format for PyInstaller
Automatically creates multiple sizes for best quality

Requirements:
    pip install Pillow

Usage:
    python create_icon.py input_image.png
    python create_icon.py input_image.jpg output_icon.ico
"""

import sys
import os
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    print("❌ Error: Pillow is not installed!")
    print("\nPlease install it with:")
    print("  pip install Pillow")
    sys.exit(1)


def create_ico(input_path, output_path="icon.ico"):
    """
    Create a multi-size .ico file from an input image
    
    Args:
        input_path: Path to input image (PNG, JPG, etc.)
        output_path: Path for output .ico file (default: icon.ico)
    """
    print(f"\n{'='*70}")
    print("  Icon Creator for PyInstaller")
    print(f"{'='*70}\n")
    
    # Validate input file
    if not os.path.exists(input_path):
        print(f"❌ Error: Input file '{input_path}' not found!")
        return False
    
    try:
        # Open the image
        print(f"📂 Opening image: {input_path}")
        img = Image.open(input_path)
        print(f"   Original size: {img.size[0]}x{img.size[1]}")
        print(f"   Format: {img.format}")
        print(f"   Mode: {img.mode}")
        
        # Convert to RGBA if needed (for transparency)
        if img.mode != 'RGBA':
            print(f"   Converting to RGBA mode...")
            img = img.convert('RGBA')
        
        # Define icon sizes (Windows standard)
        icon_sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
        
        print(f"\n🎨 Creating icon with multiple sizes:")
        print(f"   Sizes: {', '.join([f'{w}x{h}' for w, h in icon_sizes])}")
        
        # Create resized images for each size
        icon_images = []
        for size in icon_sizes:
            print(f"   ✓ Creating {size[0]}x{size[1]} version...")
            resized = img.resize(size, Image.Resampling.LANCZOS)
            icon_images.append(resized)
        
        # Save as .ico with all sizes
        print(f"\n💾 Saving icon to: {output_path}")
        img.save(
            output_path,
            format='ICO',
            sizes=icon_sizes
        )
        
        # Verify output
        output_size = os.path.getsize(output_path)
        print(f"   ✓ Icon saved successfully!")
        print(f"   File size: {output_size:,} bytes ({output_size/1024:.1f} KB)")
        
        print(f"\n{'='*70}")
        print("  ✅ Icon created successfully!")
        print(f"{'='*70}\n")
        
        print("📋 Next steps:")
        print(f"  1. Verify icon: Open {output_path} in an image viewer")
        print(f"  2. Use in PyInstaller:")
        print(f"     - Place in same folder as your script")
        print(f"     - Run: pyinstaller --icon={output_path} your_script.py")
        print(f"     - Or just run build.bat / build.sh (auto-detects)")
        print()
        
        return True
        
    except Exception as e:
        print(f"\n❌ Error creating icon: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main function to handle command line arguments"""
    
    if len(sys.argv) < 2:
        print("Usage: python create_icon.py <input_image> [output_icon.ico]")
        print("\nExamples:")
        print("  python create_icon.py logo.png")
        print("  python create_icon.py logo.jpg my_icon.ico")
        print("  python create_icon.py image.png icon.ico")
        print("\nSupported input formats: PNG, JPG, JPEG, BMP, GIF")
        print("Output format: ICO (Windows icon)")
        sys.exit(1)
    
    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else "icon.ico"
    
    # Ensure output has .ico extension
    if not output_path.lower().endswith('.ico'):
        output_path += '.ico'
    
    success = create_ico(input_path, output_path)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
