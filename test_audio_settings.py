#!/usr/bin/env python3
"""
Quick test script to verify audio settings are being applied correctly.
Run this to test different blocksize values and hear the difference.
"""
import sys
import time
import sounddevice as sd
import numpy as np

def test_audio_quality(blocksize, duration=5):
    """
    Test audio passthrough with a specific blocksize.

    Args:
        blocksize: Block size in frames
        duration: Test duration in seconds
    """
    print(f"\n{'='*60}")
    print(f"Testing with blocksize={blocksize}")
    print(f"{'='*60}")

    # List devices
    devices = sd.query_devices()

    # Find default input and output
    default_input = sd.default.device[0]
    default_output = sd.default.device[1]

    print(f"Input device:  [{default_input}] {devices[default_input]['name']}")
    print(f"Output device: [{default_output}] {devices[default_output]['name']}")
    print(f"Sample rate: 48000 Hz")
    print(f"Block size: {blocksize} frames ({blocksize/48000*1000:.1f}ms)")
    print(f"\nSpeak into your microphone for {duration} seconds...")
    print(f"Listen for audio quality (clarity, distortion, latency)\n")

    # Setup audio callback
    def callback(indata, outdata, frames, time, status):
        if status:
            print(f"Status: {status}")
        outdata[:] = indata

    # Start stream
    try:
        with sd.Stream(
            samplerate=48000,
            blocksize=blocksize,
            channels=1,
            dtype='float32',
            latency=0.05,
            callback=callback
        ):
            time.sleep(duration)
        print("✓ Test complete")
    except Exception as e:
        print(f"✗ Error: {e}")

def main():
    print("Audio Settings Quality Test")
    print("="*60)
    print("This script will test different blocksize values.")
    print("Listen carefully to the audio quality as each test runs.")
    print("\nExpected results:")
    print("  128-256:  Low latency, may sound choppy/robotic")
    print("  512-1024: Good balance of quality and latency")
    print("  2048+:    Best quality, higher latency")

    # Test different blocksizes
    test_sizes = [256, 512, 1024, 2048]

    for size in test_sizes:
        input(f"\nPress Enter to test blocksize={size}...")
        test_audio_quality(size, duration=5)

    print("\n" + "="*60)
    print("Testing complete!")
    print("="*60)
    print("\nRecommendation:")
    print("  - For best quality: Use blocksize 1024 or 2048")
    print("  - For lowest latency: Use blocksize 256 or 512")
    print("  - Balanced (recommended): Use blocksize 1024")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(0)
