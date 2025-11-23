# Auto-Restart Feature for Audio Settings

## Overview

The microphone monitoring system now **automatically restarts** when you change audio quality settings (blocksize, sample rate, latency) if monitoring is currently enabled.

## Why Auto-Restart is Needed

Audio streams have **immutable parameters** that are set at creation time:

```python
stream = sd.InputStream(
    samplerate=48000,      # Cannot be changed while running
    blocksize=2048,        # Cannot be changed while running
    latency=0.05,          # Cannot be changed while running
)
```

To apply new settings, we must:
1. **Stop** the old streams
2. **Destroy** them
3. **Create** new streams with the new parameters
4. **Start** the new streams

## What Triggers Auto-Restart

The following changes will automatically restart monitoring **if it's enabled**:

### 1. **Microphone Device Changes**
- Changing Mic 1 device
- Changing Mic 2 device
- Changing output device

### 2. **Audio Quality Settings**
- **Block Size** (128-4096 frames)
- **Sample Rate** (8000-96000 Hz)
- **Latency** (0.01-0.5 seconds)

### 3. **Volume Changes DO NOT Restart**
Volume/gain changes can be applied in real-time without restarting streams because they're applied to the audio data **after** it's captured.

## User Experience

### Before (Manual Restart Required):
1. User changes blocksize to 2048
2. ❌ No effect - still using old value
3. User must click "Disable Monitoring"
4. User must click "Enable Monitoring"
5. ✅ New settings take effect

### After (Auto-Restart):
1. User changes blocksize to 2048
2. ✅ Monitoring automatically restarts with new value
3. Notification: "Block size updated to 2048 (monitoring auto-restarted)"

## Implementation Details

### Backend (Python)

#### New Methods in `karaoke.py`:
```python
def set_mic_blocksize(self, blocksize):
    """Set blocksize and auto-restart if monitoring enabled."""
    self.mic_blocksize = blocksize
    self.change_preferences("mic_blocksize", blocksize)
    if self.mic_monitoring_enabled:
        self.restart_mic_monitoring()

def set_mic_samplerate(self, samplerate):
    """Set sample rate and auto-restart if monitoring enabled."""
    # Similar implementation

def set_mic_latency(self, latency):
    """Set latency and auto-restart if monitoring enabled."""
    # Similar implementation
```

#### Restart Logic:
```python
def restart_mic_monitoring(self):
    """Restart monitoring with current settings."""
    if self.mic_monitoring_enabled:
        self.stop_mic_monitoring()
        self.start_mic_monitoring()
```

### Frontend (JavaScript)

#### Auto-Restart Handler:
```javascript
function handleAdvancedSettingChange(endpoint, value, settingName) {
    $.ajax({
        url: endpoint,
        method: "POST",
        contentType: "application/json",
        data: JSON.stringify(value),
        success: function(data) {
            if (data.restarted) {
                // Show "auto-restarted" message
            }
        }
    });
}
```

### API Endpoints

#### POST `/audio/settings/blocksize`
```json
{
    "blocksize": 2048
}
```

Response:
```json
{
    "success": true,
    "blocksize": 2048,
    "restarted": true  // Indicates monitoring was restarted
}
```

#### POST `/audio/settings/samplerate`
```json
{
    "samplerate": 48000
}
```

#### POST `/audio/settings/latency`
```json
{
    "latency": 0.05
}
```

## Logs

When settings change with monitoring enabled, you'll see:

```
Block size changed to 2048, restarting monitoring...
Stopped microphone monitoring
Starting microphone monitoring with:
  Sample rate: 48000 Hz
  Block size: 2048 frames
  Latency: 0.05 seconds
✓ Successfully started microphone monitoring with 2 input(s)
```

## Benefits

1. **Better UX** - No manual disable/enable cycle needed
2. **Instant Feedback** - Settings apply immediately
3. **Clear Indication** - User knows when restart happened
4. **Seamless** - Brief audio interruption (< 1 second)

## Technical Notes

### Restart Duration
The restart process takes approximately:
- Stop streams: ~10-50ms
- Create new streams: ~50-100ms
- Start streams: ~10-50ms
- **Total: ~100-200ms** (brief audio gap)

### Thread Safety
All audio operations use locks (`self._lock`) to prevent race conditions during restart.

### Error Handling
If restart fails:
- Monitoring is left disabled
- Error is logged
- User is notified via API response

## Testing

To test the auto-restart feature:

1. Enable monitoring
2. Change block size from 1024 to 2048
3. Watch logs for restart message
4. Verify audio quality improves
5. Check notification shows "auto-restarted"

## Future Enhancements

Possible improvements:
- Add progress indicator during restart
- Fade out/in audio during restart
- Save last N settings for quick switching
- Preset profiles (Low Latency, High Quality, Balanced)
