# Adding Custom Icons to PyInstaller Executables

## 🎨 Quick Guide

### Step 1: Get Your Icon File

You need different icon formats for different platforms:

| Platform | Format | Recommended Sizes |
|----------|--------|-------------------|
| Windows | `.ico` | 16x16, 32x32, 48x48, 256x256 |
| macOS | `.icns` | 16x16, 32x32, 128x128, 256x256, 512x512 |
| Linux | `.ico` or `.png` | 48x48, 256x256 |

---

## 🖼️ Method 1: Create Icon from Image

### Using Online Converters (Easiest)

1. **Prepare your image:**
   - Use PNG or JPG
   - Square format (e.g., 512x512 pixels)
   - Simple design works best
   - Transparent background recommended

2. **Convert online:**
   - **For Windows (.ico):**
     - https://convertio.co/png-ico/
     - https://www.icoconverter.com/
     - https://favicon.io/favicon-converter/
   
   - **For macOS (.icns):**
     - https://cloudconvert.com/png-to-icns
     - https://anyconv.com/png-to-icns-converter/

3. **Download and save:**
   ```
   your_project/
   ├── sync_folder.py
   ├── icon.ico         ← Save here (Windows)
   └── icon.icns        ← Save here (macOS)
   ```

---

### Using Desktop Tools

#### Windows - IcoFX (Professional)
```
1. Download IcoFX (free for personal use)
2. Open your image
3. File → Save As → ICO format
4. Select multiple sizes (16, 32, 48, 256)
5. Save as "icon.ico"
```

#### macOS - Image2icon (Free)
```
1. Download Image2icon from Mac App Store
2. Drag your PNG into the app
3. Export as .icns
4. Save as "icon.icns"
```

#### GIMP (Cross-platform, Free)
```
1. Install GIMP
2. Open your image
3. Image → Scale Image → 256x256
4. File → Export As → icon.ico
5. Check "Compressed (PNG)" option
6. Select icon depths (8 bpp, 32 bpp)
```

#### ImageMagick (Command Line)
```bash
# Install ImageMagick
# Windows: choco install imagemagick
# macOS: brew install imagemagick
# Linux: sudo apt install imagemagick

# Convert to Windows icon
magick convert image.png -define icon:auto-resize=256,128,64,48,32,16 icon.ico

# Convert to macOS icon
magick convert image.png -resize 512x512 icon.iconset/icon_512x512.png
# ... (create all sizes, then)
iconutil -c icns icon.iconset
```

---

## 🔧 Method 2: Use in PyInstaller

### Option A: Using build.bat (Windows)

The script **automatically detects** if `icon.ico` exists!

1. **Place icon file:**
   ```
   your_project/
   ├── sync_folder.py
   ├── icon.ico         ← Just add this file
   └── build.bat
   ```

2. **Run build:**
   ```cmd
   build.bat
   ```

That's it! The script will automatically use your icon.

---

### Option B: Using build.sh (Linux/macOS)

Also **automatically detects** icons!

1. **Place icon file:**
   ```
   your_project/
   ├── sync_folder.py
   ├── icon.ico         ← Linux
   ├── icon.icns        ← macOS
   └── build.sh
   ```

2. **Run build:**
   ```bash
   ./build.sh
   ```

Automatically uses the correct icon for your platform!

---

### Option C: Using build_exe.py

Also **automatically detects** icons!

1. **Place icon file:**
   ```
   your_project/
   ├── sync_folder.py
   ├── icon.ico
   └── build_exe.py
   ```

2. **Run build:**
   ```bash
   python build_exe.py
   ```

---

### Option D: Manual PyInstaller Command

```bash
# Windows
pyinstaller --name=sync_folder --onefile --icon=icon.ico sync_folder.py

# macOS
pyinstaller --name=sync_folder --onefile --icon=icon.icns sync_folder.py

# Linux
pyinstaller --name=sync_folder --onefile --icon=icon.ico sync_folder.py
```

---

### Option E: Using .spec File

Edit `sync_folder.spec`:

```python
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='sync_folder',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico'  # ← Add this line (or icon.icns for macOS)
)
```

Then build:
```bash
pyinstaller sync_folder.spec
```

---

## 🎨 Free Icon Resources

### Download Ready-Made Icons

1. **Icons8** - https://icons8.com/
   - Free for attribution
   - Multiple formats
   - Huge collection

2. **Flaticon** - https://www.flaticon.com/
   - Free with attribution
   - Vector formats
   - Easy customization

3. **IconFinder** - https://www.iconfinder.com/
   - Free and premium icons
   - High quality
   - Commercial license available

4. **Font Awesome** - https://fontawesome.com/
   - Free icons
   - Can export as PNG
   - Popular and recognizable

### Search Terms for Your App

Try searching for:
- "folder sync icon"
- "file transfer icon"
- "backup icon"
- "synchronize icon"
- "cloud sync icon"
- "folder copy icon"

---

## 💡 Design Recommendations

### For Best Results:

✅ **DO:**
- Use simple, clear designs
- Use bold lines (visible at small sizes)
- Test at 16x16 pixels (smallest size)
- Use high contrast colors
- Use square canvas (512x512 recommended)
- Use transparent background for modern look

❌ **DON'T:**
- Use tiny details (won't be visible)
- Use thin lines (disappear at small sizes)
- Use complex gradients (become muddy)
- Use too many colors (keep it simple)
- Use text (hard to read when small)

### Icon Size Requirements

**Windows (.ico):**
```
Required sizes (in one .ico file):
- 16x16   (taskbar, small icons)
- 32x32   (desktop shortcuts)
- 48x48   (file explorer)
- 256x256 (high-DPI displays)

Optional but recommended:
- 128x128 (better scaling)
```

**macOS (.icns):**
```
Required sizes (in one .icns file):
- 16x16
- 32x32
- 128x128
- 256x256
- 512x512 (Retina displays)

Optional:
- 1024x1024 (future-proofing)
```

---

## 🧪 Testing Your Icon

### Windows

1. **Build the executable:**
   ```cmd
   build.bat
   ```

2. **Check in Windows Explorer:**
   - Navigate to `dist/` folder
   - Look at `sync_folder.exe`
   - Should show your custom icon

3. **Create a shortcut:**
   - Right-click → Create shortcut
   - Place on desktop
   - Verify icon appears correctly

4. **Check in different views:**
   - Large icons view
   - Small icons view
   - List view
   - Details view

### macOS

1. **Build the executable:**
   ```bash
   ./build.sh
   ```

2. **Check in Finder:**
   - Open `dist/` folder
   - Look at `sync_folder` executable
   - Icon should appear

3. **Get Info:**
   - Right-click → Get Info
   - Icon should show at top left

### Linux

1. **Build the executable:**
   ```bash
   ./build.sh
   ```

2. **Check in file manager:**
   - Icon support varies by desktop environment
   - GNOME, KDE usually show icons
   - Some lightweight DEs may not

---

## 🔍 Troubleshooting

### Icon Doesn't Appear After Build

**Problem:** Built executable still shows default Python icon

**Solutions:**

1. **Verify icon file exists:**
   ```bash
   ls -la icon.ico
   # Should show the file
   ```

2. **Check icon is valid:**
   - Open icon file in image viewer
   - Should show properly
   - Try re-exporting from converter

3. **Rebuild with clean cache:**
   ```bash
   # Delete cache
   rm -rf build/ dist/ *.spec
   
   # Rebuild
   pyinstaller --icon=icon.ico --onefile sync_folder.py
   ```

4. **Windows: Clear icon cache:**
   ```cmd
   # Delete icon cache
   del %localappdata%\IconCache.db /a
   
   # Restart Windows Explorer
   taskkill /f /im explorer.exe
   start explorer.exe
   ```

---

### Icon Looks Blurry or Pixelated

**Problem:** Icon is low quality at certain sizes

**Solution:** Ensure multiple sizes in .ico file

```bash
# Use ImageMagick to create multi-size icon
magick convert original.png -define icon:auto-resize=256,128,64,48,32,16 icon.ico
```

Or use online converter with "multiple sizes" option.

---

### Icon Works on Windows but not macOS

**Problem:** Used .ico on macOS

**Solution:** macOS needs .icns format

```bash
# Convert PNG to ICNS
# Use online converter or:
sips -s format icns original.png --out icon.icns
```

---

### Build Script Says "Icon Not Found"

**Problem:** Icon file in wrong location

**Solution:** Ensure icon is in the same directory as Python script

```
✅ Correct:
your_project/
├── sync_folder.py
├── icon.ico
└── build.bat

❌ Wrong:
your_project/
├── sync_folder.py
├── build.bat
└── icons/
    └── icon.ico
```

---

### Icon Shows in Explorer but not in Taskbar

**Problem:** Windows icon cache issue

**Solution:**

1. **Rebuild with explicit sizes:**
   ```bash
   # Create proper multi-size icon
   ```

2. **Clear Windows icon cache:**
   ```cmd
   del %localappdata%\IconCache.db /a
   taskkill /f /im explorer.exe
   start explorer.exe
   ```

---

## 📋 Step-by-Step Checklist

### For Windows Users

- [ ] Prepare square image (512x512 PNG)
- [ ] Convert to .ico using online tool
- [ ] Save as `icon.ico` in project folder
- [ ] Verify file exists: `dir icon.ico`
- [ ] Run `build.bat`
- [ ] Check `dist/sync_folder.exe` has custom icon
- [ ] Test by creating desktop shortcut
- [ ] Clear icon cache if needed

### For macOS Users

- [ ] Prepare square image (512x512 PNG)
- [ ] Convert to .icns using online tool or Image2icon
- [ ] Save as `icon.icns` in project folder
- [ ] Verify file exists: `ls icon.icns`
- [ ] Run `./build.sh`
- [ ] Check `dist/sync_folder` has custom icon
- [ ] Test in Finder
- [ ] Verify with Get Info

### For Linux Users

- [ ] Prepare square image (256x256 PNG)
- [ ] Convert to .ico using GIMP or online tool
- [ ] Save as `icon.ico` in project folder
- [ ] Verify file exists: `ls icon.ico`
- [ ] Run `./build.sh`
- [ ] Check in file manager (if supported)

---

## 🎨 Example Icons

### Sync Folder Theme Ideas

**Option 1: Folder with Arrows**
```
🗁 ⇄  (Folder with bidirectional arrows)
Color: Blue/Green
Style: Flat, modern
```

**Option 2: Two Folders**
```
🗁→🗁  (Two folders with arrow between)
Color: Orange/Blue
Style: Material design
```

**Option 3: Folder with Sync Symbol**
```
🗁 ⟲  (Folder with circular arrows)
Color: Purple/Teal
Style: Minimalist
```

**Option 4: Cloud + Folder**
```
☁️→🗁  (Cloud to folder)
Color: Blue gradient
Style: Modern, glossy
```

---

## 💼 Commercial Use

### Free for Commercial Use

✅ **Icons8** - Free with attribution, or $20/month for no attribution
✅ **Font Awesome** - Free tier available
✅ **Flaticon** - Free with attribution
✅ **IconFinder** - Some free, some premium

### Create Your Own

1. **Use Figma (Free):**
   - Design icon in Figma
   - Export as PNG
   - Convert to .ico/.icns

2. **Use Inkscape (Free):**
   - Vector graphics editor
   - Export at multiple sizes
   - Completely free

3. **Hire a Designer:**
   - Fiverr: $5-$50
   - Upwork: $20-$100
   - 99designs: $100-$500

---

## 🚀 Quick Start

**Fastest way to get started RIGHT NOW:**

1. Go to https://www.icoconverter.com/
2. Upload any square image you like
3. Download the .ico file
4. Save as `icon.ico` in your project folder
5. Run `build.bat` (Windows) or `./build.sh` (Mac/Linux)
6. Done! Your exe has a custom icon!

**Total time: 2 minutes** ⏱️

---

## 📚 Additional Resources

- **PyInstaller Icons Docs:** https://pyinstaller.org/en/stable/usage.html#icons
- **ICO Format Spec:** https://en.wikipedia.org/wiki/ICO_(file_format)
- **ICNS Format Spec:** https://en.wikipedia.org/wiki/Apple_Icon_Image_format
- **Icon Design Guide:** https://developer.apple.com/design/human-interface-guidelines/icons

---

## ✅ Summary

**To add a custom icon:**

1. Get/create a square image (512x512)
2. Convert to .ico (Windows) or .icns (macOS)
3. Save as `icon.ico` in project folder
4. Run your build script (build.bat/build.sh/build_exe.py)
5. Done! Your executable has a custom icon!

**All provided build scripts automatically detect and use icons if present!**

No code changes needed - just add the icon file and build! 🎉
