import os
import sys
import subprocess
from PyQt6.QtWidgets import QApplication

# Ensure parent directory is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def generate_ico():
    print("Generating application icon...")
    app = QApplication(sys.argv)
    from src.icons import get_pixmap_from_base64
    
    # Render a high resolution 256x256 icon
    pixmap = get_pixmap_from_base64(256)
    
    # Save as .ico
    success = pixmap.save("icon.ico", "ICO")
    if success:
        print("icon.ico created successfully.")
    else:
        print("Failed to create icon.ico. Falling back to build without icon.")

def compile_exe():
    print("Compiling FastShot using PyInstaller...")
    
    # PyInstaller arguments
    # --onefile: single executable
    # --noconsole: no console window
    # --name="FastShot": name of executable
    # --add-data: we don't have external assets since everything (SVGs) is embedded in python!
    cmd = [
        "pyinstaller",
        "--onefile",
        "--noconsole",
        "--name=FastShot",
        "--clean"
    ]
    
    if os.path.exists("icon.ico"):
        cmd.append("--icon=icon.ico")
        
    cmd.append(os.path.join("src", "main.py"))
    
    print(f"Running command: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    print("--- PyInstaller Output ---")
    print(result.stdout)
    
    if result.stderr:
        print("--- PyInstaller Errors/Warnings ---")
        print(result.stderr)
        
    if result.returncode == 0:
        print("\nSUCCESS! Standalone executable created in 'dist/FastShot.exe'")
    else:
        print(f"\nFAILURE! PyInstaller exited with code {result.returncode}")

if __name__ == "__main__":
    generate_ico()
    compile_exe()
