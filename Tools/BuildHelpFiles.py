import os
import zipfile
import shutil
import subprocess
import sys

HELP_FILE_EXTENSIONS = (
    '.html', '.htm', '.hhp', '.hhc', '.hhk', '.css',
    '.png', '.jpg', '.jpeg', '.gif', '.svg'
)

def create_help_zip(lang, doc_dir, base_dir):
    """Create a ZIP file for the specified language from its doc directory."""
    output_filename = f"Help-ADEditor-{lang}.zip"
    output_path = os.path.join(base_dir, 'langs', output_filename)

    print(f"Creating {output_filename} from {doc_dir}...")

    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Create ZIP file
    with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
        # Walk through the directory
        for root, dirs, files in os.walk(doc_dir):
            for file in files:
                # Filter for relevant files (html, hhp, hhc, hhk, images, css, etc.)
                if file.endswith(HELP_FILE_EXTENSIONS):
                    file_path = os.path.join(root, file)
                    # Calculate arcname (relative path inside zip)
                    arcname = os.path.relpath(file_path, doc_dir)
                    zipf.write(file_path, arcname)
                    print(f"  Added {arcname}")

    print(f"Successfully created {output_filename}")

def _find_hhc_executable():
    """Return the HTML Help Workshop compiler path if available."""
    env_path = os.environ.get("HHC_EXE") or os.environ.get("HTML_HELP_COMPILER")
    if env_path and os.path.isfile(env_path):
        return env_path

    path_candidate = shutil.which("hhc.exe") or shutil.which("hhc")
    if path_candidate:
        return path_candidate

    search_paths = []
    for env_name in ("ProgramFiles(x86)", "ProgramFiles"):
        base_path = os.environ.get(env_name)
        if base_path:
            search_paths.append(os.path.join(base_path, "HTML Help Workshop", "hhc.exe"))

    for candidate in search_paths:
        if os.path.isfile(candidate):
            return candidate

    return None

def _rewrite_hhp_compiled_file(hhp_path, compiled_output_path):
    """Temporarily rewrite the 'Compiled file=' entry in an HHP project."""
    with open(hhp_path, "r", encoding="utf-8", errors="ignore") as hhp_file:
        original_content = hhp_file.read()

    lines = original_content.splitlines()
    updated_lines = []
    found = False
    for line in lines:
        if line.strip().lower().startswith("compiled file="):
            updated_lines.append(f"Compiled file={compiled_output_path}")
            found = True
        else:
            updated_lines.append(line)

    if not found:
        return None

    updated_content = "\n".join(updated_lines)
    if original_content.endswith("\n"):
        updated_content += "\n"

    with open(hhp_path, "w", encoding="utf-8", errors="ignore") as hhp_file:
        hhp_file.write(updated_content)

    return original_content

def create_help_chm(lang, doc_dir, base_dir, hhc_exe):
    """Create a CHM file for the specified language from its HHP project."""
    hhp_files = [name for name in os.listdir(doc_dir) if name.lower().endswith(".hhp")]
    if not hhp_files:
        print(f"Skipping CHM for {lang}: no .hhp project found in {doc_dir}")
        return False

    hhp_path = os.path.join(doc_dir, hhp_files[0])
    output_filename = f"Help-ADEditor-{lang}.chm"
    output_path = os.path.join(base_dir, 'langs', output_filename)

    print(f"Creating {output_filename} from {hhp_path}...")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    if os.path.isfile(output_path):
        os.remove(output_path)

    original_hhp_content = _rewrite_hhp_compiled_file(hhp_path, output_path)
    if original_hhp_content is None:
        print(f"Skipping CHM for {lang}: unable to read 'Compiled file=' from {hhp_path}")
        return False

    try:
        result = subprocess.run(
            [hhc_exe, hhp_path],
            cwd=doc_dir,
            capture_output=True,
            text=True,
            shell=False,
        )
    finally:
        with open(hhp_path, "w", encoding="utf-8", errors="ignore") as hhp_file:
            hhp_file.write(original_hhp_content)

    if result.stdout:
        print(result.stdout.strip())
    if result.stderr:
        print(result.stderr.strip())

    if not os.path.isfile(output_path):
        if result.returncode != 0:
            print(f"CHM compilation failed for {lang} (exit code {result.returncode})")
        print(f"CHM compilation failed for {lang}: output file not found at {output_path}")
        return False

    if result.returncode != 0:
        print(
            f"CHM compiler returned exit code {result.returncode} for {lang}, "
            "but the output file was created successfully."
        )

    print(f"Successfully created {output_filename}")
    return True

def main():
    # Define paths
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    docs_root = os.path.join(base_dir, 'doc')
    build_chm = sys.platform.startswith("win")
    hhc_exe = _find_hhc_executable() if build_chm else None
    
    if not os.path.exists(docs_root):
        print(f"Error: Documentation root '{docs_root}' not found.")
        return

    if build_chm and not hhc_exe:
        print("Warning: HTML Help Workshop compiler (hhc.exe) not found. CHM files will not be generated.")

    # List all subdirectories in doc/
    found_langs = 0
    for item in os.listdir(docs_root):
        item_path = os.path.join(docs_root, item)
        if os.path.isdir(item_path):
            # We assume the directory name is the language code (e.g., 'en', 'fr')
            # skip hidden folders (starting with .)
            if not item.startswith('.'):
                create_help_zip(item, item_path, base_dir)
                if hhc_exe:
                    create_help_chm(item, item_path, base_dir, hhc_exe)
                found_langs += 1
    
    if found_langs == 0:
        print("No language folders found in 'doc/'.")
    else:
        print(f"Processed {found_langs} language(s).")

if __name__ == "__main__":
    main()
