import sys
import base64
import os
import re
import subprocess
from pathlib import Path

def change_icon(image_path):
    if not os.path.exists(image_path):
        print(f"Error: File not found: {image_path}")
        sys.exit(1)

    print(f"Reading image: {image_path}")
    try:
        with open(image_path, "rb") as f:
            b64_str = base64.b64encode(f.read()).decode("utf-8")
    except Exception as e:
        print(f"Error reading image: {e}")
        sys.exit(1)

    project_dir = Path(__file__).parent.absolute()
    icons_py_path = project_dir / "src" / "icons.py"
    
    if not icons_py_path.exists():
        print(f"Error: Could not find {icons_py_path}")
        sys.exit(1)

    print("Updating src/icons.py...")
    try:
        with open(icons_py_path, "r", encoding="utf-8") as f:
            content = f.read()

        new_content = re.sub(
            r'BASE64_APP_ICON = ".*?"',
            f'BASE64_APP_ICON = "{b64_str}"',
            content,
            flags=re.DOTALL
        )

        with open(icons_py_path, "w", encoding="utf-8") as f:
            f.write(new_content)
    except Exception as e:
        print(f"Error updating icons.py: {e}")
        sys.exit(1)

    print("Updated src/icons.py with new base64 image.")
    print("\nRegenerating executable icon and building the app...")
    
    build_script = project_dir / "build_exe.py"
    if build_script.exists():
        try:
            subprocess.run([sys.executable, str(build_script)], cwd=str(project_dir), check=True)
            print("\nSuccessfully updated the icon and rebuilt the application!")
        except subprocess.CalledProcessError as e:
            print(f"\nError occurred while building the app: {e}")
    else:
        print("Warning: build_exe.py not found, could not automatically rebuild the executable.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python change_icon.py <path_to_new_icon.png_or_ico>")
        sys.exit(1)
        
    image_file = sys.argv[1]
    change_icon(image_file)
