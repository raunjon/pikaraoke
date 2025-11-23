"""
Audio device enumeration and management for microphone inputs.
"""
import queue
import threading
from typing import List, Dict, Optional, Tuple
import numpy as np

try:
    import sounddevice as sd
except ImportError:
    sd = None


class AudioDeviceManager:
    """Manages audio device enumeration and multi-microphone live monitoring."""

    def __init__(self):
        self.in_streams = []
        self.out_stream = None
        self.queues = []
        self.gains = []
        self.is_monitoring = False
        self.monitor_thread = None
        self._lock = threading.Lock()

    def get_input_devices(self) -> List[Dict]:
        """
        Get list of available input (microphone) devices.

        Returns:
            List of dicts with device info: {id, name, hostapi, max_channels}
        """
        if sd is None:
            return []

        devices = sd.query_devices()
        hostapis = sd.query_hostapis()

        def get_hostapi_name(i):
            try:
                return hostapis[i]["name"]
            except (IndexError, KeyError):
                return "Unknown"

        input_devices = []
        for idx, device in enumerate(devices):
            if device["max_input_channels"] > 0:
                input_devices.append({
                    "id": idx,
                    "name": device["name"],
                    "hostapi": get_hostapi_name(device["hostapi"]),
                    "max_channels": device["max_input_channels"],
                    "default_samplerate": int(device["default_samplerate"])
                })

        return input_devices

    def get_output_devices(self) -> List[Dict]:
        """
        Get list of available output (speaker) devices.

        Returns:
            List of dicts with device info: {id, name, hostapi, max_channels}
        """
        if sd is None:
            return []

        devices = sd.query_devices()
        hostapis = sd.query_hostapis()

        def get_hostapi_name(i):
            try:
                return hostapis[i]["name"]
            except (IndexError, KeyError):
                return "Unknown"

        output_devices = []
        for idx, device in enumerate(devices):
            if device["max_output_channels"] > 0:
                output_devices.append({
                    "id": idx,
                    "name": device["name"],
                    "hostapi": get_hostapi_name(device["hostapi"]),
                    "max_channels": device["max_output_channels"],
                    "default_samplerate": int(device["default_samplerate"])
                })

        return output_devices

    def get_default_input_device(self) -> Optional[int]:
        """Get the default input device ID."""
        if sd is None:
            return None
        try:
            return sd.default.device[0]
        except (AttributeError, IndexError):
            return None

    def get_default_output_device(self) -> Optional[int]:
        """Get the default output device ID."""
        if sd is None:
            return None
        try:
            return sd.default.device[1]
        except (AttributeError, IndexError):
            return None

    def start_monitoring(
        self,
        input_device_ids: List[int],
        output_device_id: int,
        mic_gains: List[float],
        samplerate: int = 48000,
        blocksize: int = 1024,
        latency: float = 0.9,
        in_channels: int = 1,
        out_channels: int = 2,
        limiter: float = 0.98
    ) -> bool:
        """
        Start live monitoring of multiple microphone inputs.

        Args:
            input_device_ids: List of input device IDs to monitor (max 2)
            output_device_id: Output device ID for playback
            mic_gains: List of gain values for each mic (0.0-10.0)
            samplerate: Sample rate in Hz
            blocksize: Block size in frames
            latency: Target latency in seconds
            in_channels: Input channels per mic
            out_channels: Output channels
            limiter: Hard-clip limit (0.0-1.0)

        Returns:
            True if monitoring started successfully
        """
        if sd is None:
            return False

        # Debug logging
        print(f"[AudioDeviceManager] start_monitoring called with:")
        print(f"  samplerate={samplerate}, blocksize={blocksize}, latency={latency}")

        with self._lock:
            # Stop existing monitoring if running
            if self.is_monitoring:
                self.stop_monitoring()

            # Limit to 2 microphones
            input_device_ids = input_device_ids[:2]
            mic_gains = mic_gains[:2]

            # Ensure we have gains for all mics
            while len(mic_gains) < len(input_device_ids):
                mic_gains.append(1.0)

            self.gains = mic_gains
            self.queues = [queue.Queue(maxsize=4) for _ in input_device_ids]

            # Create input callback factory
            def make_input_callback(q):
                def callback(indata, frames, time, status):
                    if status:
                        print(f"Input status: {status}", flush=True)
                    try:
                        q.put_nowait(indata.copy())
                    except queue.Full:
                        try:
                            q.get_nowait()
                        except queue.Empty:
                            pass
                        q.put_nowait(indata.copy())
                return callback

            # Create input streams
            self.in_streams = []
            for device_id, q in zip(input_device_ids, self.queues):
                try:
                    stream = sd.InputStream(
                        samplerate=samplerate,
                        blocksize=blocksize if blocksize > 0 else None,
                        channels=in_channels,
                        dtype="float32",
                        latency=latency,
                        device=device_id,
                        callback=make_input_callback(q),
                    )
                    self.in_streams.append(stream)
                except Exception as e:
                    print(f"Error creating input stream for device {device_id}: {e}")
                    # Clean up already created streams
                    for s in self.in_streams:
                        try:
                            s.close()
                        except:
                            pass
                    self.in_streams = []
                    return False

            # Create output callback
            clip = float(limiter)

            def output_callback(outdata, frames, time, status):
                if status:
                    print(f"Output status: {status}", flush=True)

                blocks = []
                for q in self.queues:
                    try:
                        b = q.get_nowait()
                    except queue.Empty:
                        b = np.zeros((frames, in_channels), dtype=np.float32)
                    blocks.append(b)

                if blocks:
                    stack = np.stack(blocks, axis=0)  # (M, F, C)
                    # Get current gains dynamically for real-time volume control
                    gains_arr = np.array(self.gains, dtype=np.float32)[:, None, None]  # (M,1,1)
                    stack *= gains_arr  # per-mic gain
                    mix = np.sum(stack, axis=0)  # (F, C)
                else:
                    mix = np.zeros((frames, in_channels), dtype=np.float32)

                # Convert mono to stereo or stereo to mono as needed
                if out_channels == 2 and mix.shape[1] == 1:
                    mix = np.repeat(mix, 2, axis=1)
                elif out_channels == 1 and mix.shape[1] == 2:
                    mix = np.mean(mix, axis=1, keepdims=True)

                # Ensure shape matches outdata
                if mix.shape[1] != outdata.shape[1]:
                    if outdata.shape[1] == 1:
                        mix = np.mean(mix, axis=1, keepdims=True)
                    else:
                        mix = np.repeat(np.mean(mix, axis=1, keepdims=True), outdata.shape[1], axis=1)

                np.clip(mix, -clip, clip, out=mix)
                outdata[:] = mix

            # Create output stream
            try:
                self.out_stream = sd.OutputStream(
                    samplerate=samplerate,
                    blocksize=blocksize if blocksize > 0 else None,
                    channels=out_channels,
                    dtype="float32",
                    latency=latency,
                    device=output_device_id,
                    callback=output_callback,
                )
            except Exception as e:
                print(f"Error creating output stream: {e}")
                for s in self.in_streams:
                    try:
                        s.close()
                    except:
                        pass
                self.in_streams = []
                return False

            # Start all streams
            try:
                for stream in self.in_streams:
                    stream.start()
                self.out_stream.start()
                self.is_monitoring = True
                return True
            except Exception as e:
                print(f"Error starting streams: {e}")
                self.stop_monitoring()
                return False

    def stop_monitoring(self):
        """Stop live monitoring and close all streams."""
        with self._lock:
            if not self.is_monitoring:
                return

            # Stop and close input streams
            for stream in self.in_streams:
                try:
                    stream.stop()
                    stream.close()
                except:
                    pass

            # Stop and close output stream
            if self.out_stream:
                try:
                    self.out_stream.stop()
                    self.out_stream.close()
                except:
                    pass

            self.in_streams = []
            self.out_stream = None
            self.queues = []
            self.is_monitoring = False

    def update_mic_gain(self, mic_index: int, gain: float):
        """
        Update gain for a specific microphone.

        Args:
            mic_index: Index of the microphone (0 or 1)
            gain: New gain value (0.0-10.0)
        """
        with self._lock:
            if 0 <= mic_index < len(self.gains):
                old_gain = self.gains[mic_index]
                self.gains[mic_index] = max(0.0, min(10.0, gain))
                print(f"[AudioDeviceManager] Mic {mic_index} gain: {old_gain:.2f} → {self.gains[mic_index]:.2f}")

    def get_monitoring_status(self) -> Dict:
        """
        Get current monitoring status.

        Returns:
            Dict with monitoring info
        """
        with self._lock:
            return {
                "is_monitoring": self.is_monitoring,
                "num_inputs": len(self.in_streams),
                "gains": self.gains.copy() if self.gains else []
            }


# Global instance
_audio_manager = None


def get_audio_manager() -> AudioDeviceManager:
    """Get the global AudioDeviceManager instance."""
    global _audio_manager
    if _audio_manager is None:
        _audio_manager = AudioDeviceManager()
    return _audio_manager
