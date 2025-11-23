# Microphone Setup Guide

This guide explains how to set up and use the microphone feature in PiKaraoke.

## Overview

PiKaraoke now supports real-time microphone monitoring with the following features:

- **Dual Microphone Support**: Connect up to 2 microphones simultaneously
- **Individual Volume Controls**: Adjust volume (gain) for each microphone independently (0.0 - 10.0)
- **Output Device Selection**: Choose which audio output device to use for microphone monitoring
- **Real-time Monitoring**: Hear microphones through speakers with minimal latency
- **Persistent Settings**: All microphone preferences are saved to `config.ini`

## Requirements

The following Python packages are required (automatically installed via poetry):

- `sounddevice` (>= 0.4.6) - For audio device enumeration and streaming
- `numpy` (>= 1.24.0) - For audio processing

## Installation

1. Install the dependencies:
   ```bash
   poetry install
   ```

2. On some systems, you may need to install PortAudio:

   **macOS:**
   ```bash
   brew install portaudio
   ```

   **Linux (Debian/Ubuntu):**
   ```bash
   sudo apt-get install portaudio19-dev python3-pyaudio
   ```

   **Raspberry Pi:**
   ```bash
   sudo apt-get install libportaudio2
   ```

## Usage

### Web Interface

1. Navigate to the **Info** page (Settings) in the PiKaraoke web interface

2. Scroll to the **Microphone Settings** section

3. Configure your microphones:

   - **Microphone 1 Device**: Select your first microphone from the dropdown
   - **Microphone 1 Volume**: Adjust the volume slider (0.0 - 10.0)
   - **Microphone 2 Device**: (Optional) Select a second microphone
   - **Microphone 2 Volume**: Adjust the second microphone's volume
   - **Output Device**: Choose where to output the microphone audio (defaults to system default)

4. Click **Enable Monitoring** to start hearing the microphones through speakers

5. Click **Disable Monitoring** to stop microphone monitoring

### Settings Persistence

All microphone settings are automatically saved to `config.ini` in the `[USERPREFERENCES]` section:

```ini
[USERPREFERENCES]
mic1_device = 2
mic2_device = 3
mic1_volume = 1.5
mic2_volume = 2.0
mic_output_device = 0
mic_monitoring_enabled = True
```

When you restart PiKaraoke, if `mic_monitoring_enabled` is `True`, microphone monitoring will automatically resume.

## Audio Configuration

### Sample Rate & Latency

The microphone monitoring system uses the following default settings:

- **Sample Rate**: 48000 Hz
- **Block Size**: 256 frames
- **Latency**: 0.03 seconds (30ms)
- **Input Channels**: 1 (mono) per microphone
- **Output Channels**: 2 (stereo)

These settings provide a good balance between audio quality and low latency. They can be adjusted in `lib/audio_devices.py` if needed.

### Volume (Gain) Control

Each microphone has an independent gain control from 0.0 to 10.0:

- **0.0**: Microphone muted
- **1.0**: Unity gain (no amplification)
- **10.0**: Maximum amplification (10x)

Be careful with high gain values as they can cause:
- Audio clipping/distortion
- Feedback loops if speakers are near microphones

### Hard Limiter

A built-in hard limiter prevents audio clipping at 0.98 (98% of maximum amplitude). This protects your speakers and prevents distortion even at high gain settings.

## Troubleshooting

### No Audio Devices Found

If you don't see any microphones in the dropdown:

1. Verify your microphone is connected
2. Check system audio settings to ensure the device is recognized
3. Try running the standalone test script:
   ```bash
   python3 live_monitor.py
   ```

### Audio Feedback Loop

If you hear a high-pitched squealing sound:

1. Reduce microphone gain/volume
2. Move microphones away from speakers
3. Use directional microphones pointing away from speakers
4. Consider using headphones for monitoring instead of speakers

### Latency Issues

If you experience noticeable audio delay:

1. Try reducing the buffer size (requires code change in `audio_devices.py`)
2. Use a lower sample rate
3. Ensure your system isn't under heavy CPU load
4. Close other audio applications

### Microphone Not Working

If a microphone isn't producing sound:

1. Check the microphone is selected in both dropdowns (device and output)
2. Verify the volume slider isn't at 0
3. Ensure monitoring is enabled (button shows "Disable Monitoring")
4. Check system audio settings/permissions
5. Test the microphone with another application
6. Check the browser console for error messages

### Permission Errors (Linux/macOS)

On some systems, audio device access requires permissions:

**Linux:**
```bash
sudo usermod -a -G audio $USER
# Log out and log back in
```

**macOS:**
System Preferences → Security & Privacy → Microphone → Allow access for Terminal/browser

## API Endpoints

The microphone feature exposes the following REST API endpoints:

### Get Audio Devices
```
GET /audio/devices
```

Returns available input/output devices and current settings.

### Set Microphone Device
```
POST /audio/mic/{mic_number}/device
Content-Type: application/json

{
  "device_id": 2
}
```

Set microphone device (mic_number: 1 or 2).

### Set Microphone Volume
```
POST /audio/mic/{mic_number}/volume
Content-Type: application/json

{
  "volume": 1.5
}
```

Set microphone volume (0.0 - 10.0).

### Set Output Device
```
POST /audio/output
Content-Type: application/json

{
  "device_id": 0
}
```

Set output device for microphone monitoring.

### Toggle Monitoring
```
POST /audio/monitoring/toggle
```

Toggle microphone monitoring on/off.

### Get Monitoring Status
```
GET /audio/monitoring/status
```

Get current monitoring status and settings.

## Technical Details

### Architecture

The microphone system uses a multi-threaded architecture:

1. **Input Streams**: One `sounddevice.InputStream` per microphone
2. **Queues**: Lock-free queues for audio data transfer between threads
3. **Output Stream**: Single `sounddevice.OutputStream` that mixes all inputs
4. **Gain Control**: Per-microphone gain applied before mixing
5. **Limiter**: Hard clipping applied to final mix

### Audio Processing Pipeline

```
Mic 1 → InputStream → Queue → Gain → \
                                      → Mix → Limiter → OutputStream → Speakers
Mic 2 → InputStream → Queue → Gain → /
```

### Integration with PiKaraoke

The microphone monitoring runs independently of video playback:

- Video audio plays through the browser
- Microphones route through the Python audio system
- Both can operate simultaneously

Note: If you want microphones to mix with video audio, you'll need to route browser audio through the same system (not currently implemented).

## Future Enhancements

Possible improvements for future versions:

- [ ] Audio effects (reverb, echo, EQ)
- [ ] Recording functionality
- [ ] Mix microphones with video playback audio
- [ ] Automatic feedback suppression
- [ ] Vocal pitch correction/auto-tune
- [ ] Multiple output device support
- [ ] Mobile app with microphone support
- [ ] Bluetooth microphone support

## Support

For issues or questions:

1. Check the main PiKaraoke documentation
2. Review system logs for error messages
3. Test with the standalone `live_monitor.py` script
4. Report issues on the GitHub repository

## Credits

The microphone feature is built on top of:

- [sounddevice](https://python-sounddevice.readthedocs.io/) - Python audio library
- [NumPy](https://numpy.org/) - Array processing
- [PortAudio](http://www.portaudio.com/) - Cross-platform audio I/O library
