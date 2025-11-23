#!/usr/bin/env python3
"""
Verify that the correct code is loaded by checking the actual function
"""
import sys
import os

# Add the parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 70)
print("CODE VERIFICATION CHECK")
print("=" * 70)

# Import the karaoke module
try:
    from pikaraoke import karaoke
    print("✓ Successfully imported karaoke module")
    print(f"  Module file: {karaoke.__file__}")
except Exception as e:
    print(f"✗ Failed to import: {e}")
    sys.exit(1)

# Check if the logging statements exist
import inspect
try:
    source = inspect.getsource(karaoke.Karaoke.start_mic_monitoring)

    print("\n" + "=" * 70)
    print("CHECKING start_mic_monitoring() METHOD")
    print("=" * 70)

    # Check for our debug logs
    checks = {
        "Starting microphone monitoring with:": "Starting microphone monitoring" in source,
        "Sample rate log": "Sample rate:" in source,
        "Block size log": "Block size:" in source,
        "Successfully started": "Successfully started" in source or "Sduccessfully started" in source,
    }

    print("\nDebug logging checks:")
    for check_name, found in checks.items():
        status = "✓" if found else "✗"
        print(f"  {status} {check_name}: {'FOUND' if found else 'MISSING'}")

    # Show the actual logging statement
    print("\n" + "-" * 70)
    print("SUCCESS LOG LINE:")
    print("-" * 70)
    for line in source.split('\n'):
        if 'Successfully started' in line or 'Sduccessfully started' in line or 'Started microphone monitoring' in line:
            print(f"  {line.strip()}")

    # Check for the old version
    if 'INFO: Started microphone monitoring' in source or 'Started microphone monitoring with' in source:
        print("\n⚠️  WARNING: Found OLD logging format!")

    print("\n" + "=" * 70)
    print("CODE SNIPPET (last 20 lines of start_mic_monitoring):")
    print("=" * 70)
    lines = source.split('\n')
    for i, line in enumerate(lines[-20:], start=len(lines)-20):
        print(f"{i:3}: {line}")

except Exception as e:
    print(f"✗ Failed to inspect source: {e}")

print("\n" + "=" * 70)
print("RECOMMENDATION:")
print("=" * 70)
print("If you see mismatches above, do the following:")
print("1. Stop pikaraoke (Ctrl+C)")
print("2. Run: ./clear_cache.sh")
print("3. Restart: pikaraoke")
print("=" * 70)
