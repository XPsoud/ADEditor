#!/usr/bin/env python3
"""
Script to update application version across all files
Usage: python UpdateVersion.py 1.2.0.60322
"""

import sys
import os
import re
from pathlib import Path

def parse_version(version_str):
    """
    Parse version string in format 'Major.Minor.Revision.Build'
    Returns tuple (major, minor, revision, build) or None if invalid
    """
    parts = version_str.split('.')
    if len(parts) != 4:
        return None
    
    try:
        return tuple(int(p) for p in parts)
    except ValueError:
        return None

def get_version_short(version_tuple):
    """Get short version format X.Y.Z from tuple"""
    return f"{version_tuple[0]}.{version_tuple[1]}.{version_tuple[2]}"

def get_version_full(version_tuple):
    """Get full version format X.Y.Z.B from tuple"""
    return f"{version_tuple[0]}.{version_tuple[1]}.{version_tuple[2]}.{version_tuple[3]}"

def update_core_version_py(file_path, version_info):
    """Update Core/version.py with new version"""
    major, minor, revision, build = version_info
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Replace each component
        content = re.sub(r'self\.Major = \d+', f'self.Major = {major}', content)
        content = re.sub(r'self\.Minor = \d+', f'self.Minor = {minor}', content)
        content = re.sub(r'self\.Revision = \d+', f'self.Revision = {revision}', content)
        content = re.sub(r'self\.Build = \d+', f'self.Build = {build}', content)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        
        return True
    except Exception as e:
        print(f"❌ Error updating {file_path}: {e}")
        return False

def update_html_version(file_path, version_tuple):
    """Update HTML files with new version (short format only) and year
    
    Only updates the current version line (after <h2>Version</h2>), 
    NOT the versions in the changelog section.
    
    Year is calculated from Build number: 202X where X is first digit of build
    """
    version_short = get_version_short(version_tuple)
    build = version_tuple[3]
    year = f"202{str(build)[0]}"
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Replace ONLY the version in the "Version" section header
        # Pattern: AutoDrive Editor (vX.Y.Z) &copy; X.P. YYYY
        # This is specific to the version display line, not the changelog
        pattern = r'(AutoDrive Editor \(v)\d+\.\d+\.\d+(\) &copy; X\.P\.) \d{4}'
        replacement = rf'\g<1>{version_short}\g<2> {year}'
        
        new_content = re.sub(pattern, replacement, content, count=1)  # Replace only FIRST occurrence
        
        if new_content != content:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            return True
        else:
            print(f"⚠️  No version pattern found in {file_path}")
            return False
    except Exception as e:
        print(f"❌ Error updating {file_path}: {e}")
        return False

def main():
    if len(sys.argv) != 2:
        print("Usage: python UpdateVersion.py 1.2.0.60322")
        print("       (format: Major.Minor.Revision.Build)")
        sys.exit(1)
    
    version_str = sys.argv[1]
    version_info = parse_version(version_str)
    
    if version_info is None:
        print(f"❌ Invalid version format: {version_str}")
        print("   Expected format: Major.Minor.Revision.Build (e.g., 1.2.0.60322)")
        sys.exit(1)
    
    # Get the ADEditor root directory
    script_dir = Path(__file__).parent
    root_dir = script_dir.parent
    
    print(f"\n{'='*60}")
    print(f"Updating version to: {get_version_full(version_info)} ({get_version_short(version_info)})")
    print(f"Root directory: {root_dir}")
    print(f"{'='*60}\n")
    
    files_to_update = [
        (root_dir / "Core" / "version.py", "core"),
        (root_dir / "doc" / "fr" / "about.html", "html"),
        (root_dir / "doc" / "en" / "about.html", "html"),
    ]
    
    success_count = 0
    failed_files = []
    
    for file_path, file_type in files_to_update:
        if not file_path.exists():
            print(f"⚠️  File not found: {file_path}")
            failed_files.append(str(file_path))
            continue
        
        print(f"Updating: {file_path.relative_to(root_dir)}", end=" ... ")
        
        if file_type == "core":
            if update_core_version_py(file_path, version_info):
                print("✓")
                success_count += 1
            else:
                failed_files.append(str(file_path))
        elif file_type == "html":
            if update_html_version(file_path, version_info):
                print("✓")
                success_count += 1
            else:
                failed_files.append(str(file_path))
    
    print(f"\n{'='*60}")
    print(f"Results: {success_count} file(s) updated", end="")
    if failed_files:
        print(f", {len(failed_files)} failed")
        for f in failed_files:
            print(f"  ❌ {f}")
    else:
        print(" ✓")
    print(f"{'='*60}\n")
    
    if failed_files:
        sys.exit(1)
    else:
        print("✓ Version updated successfully!")
        sys.exit(0)

if __name__ == "__main__":
    main()
