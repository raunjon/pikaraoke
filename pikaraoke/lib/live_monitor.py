#!/usr/bin/env python3
"""
LiveMonitor - Real-time audio monitoring and mixing for multiple microphones
Integrates with PiKaraoke to provide live microphone monitoring with effects
"""
import logging
import queue
import threading
from typing import Dict, List, Optional
import math

import numpy as np
import sounddevice as sd


class BiquadFilter:
    """Simple biquad filter for bass/treble control (lightweight for Raspberry Pi)"""

    def __init__(self, samplerate: int, filter_type: str = "lowshelf", freq: float = 100, gain_db: float = 0):
        self.samplerate = samplerate
        self.filter_type = filter_type
        self.freq = freq
        self.gain_db = gain_db
        self.z1 = 0.0
        self.z2 = 0.0
        self._update_coefficients()

    def _update_coefficients(self):
        """Calculate biquad filter coefficients"""
        A = 10 ** (self.gain_db / 40)
        w0 = 2 * math.pi * self.freq / self.samplerate
        cos_w0 = math.cos(w0)
        sin_w0 = math.sin(w0)
        alpha = sin_w0 / 2 * math.sqrt(2)

        if self.filter_type == "lowshelf":  # Bass
            b0 = A * ((A + 1) - (A - 1) * cos_w0 + 2 * math.sqrt(A) * alpha)
            b1 = 2 * A * ((A - 1) - (A + 1) * cos_w0)
            b2 = A * ((A + 1) - (A - 1) * cos_w0 - 2 * math.sqrt(A) * alpha)
            a0 = (A + 1) + (A - 1) * cos_w0 + 2 * math.sqrt(A) * alpha
            a1 = -2 * ((A - 1) + (A + 1) * cos_w0)
            a2 = (A + 1) + (A - 1) * cos_w0 - 2 * math.sqrt(A) * alpha
        else:  # highshelf - Treble
            b0 = A * ((A + 1) + (A - 1) * cos_w0 + 2 * math.sqrt(A) * alpha)
            b1 = -2 * A * ((A - 1) + (A + 1) * cos_w0)
            b2 = A * ((A + 1) + (A - 1) * cos_w0 - 2 * math.sqrt(A) * alpha)
            a0 = (A + 1) - (A - 1) * cos_w0 + 2 * math.sqrt(A) * alpha
            a1 = 2 * ((A - 1) - (A + 1) * cos_w0)
            a2 = (A + 1) - (A - 1) * cos_w0 - 2 * math.sqrt(A) * alpha

        # Normalize
        self.b0 = b0 / a0
        self.b1 = b1 / a0
        self.b2 = b2 / a0
        self.a1 = a1 / a0
        self.a2 = a2 / a0

    def set_gain(self, gain_db: float):
        """Update filter gain"""
        self.gain_db = gain_db
        self._update_coefficients()
        self.z1 = 0.0
        self.z2 = 0.0

    def process(self, audio: np.ndarray) -> np.ndarray:
        """Process audio through the filter - vectorized for performance"""
        if abs(self.gain_db) < 0.1:
            return audio  # Bypass if gain is near 0

        # Vectorized Direct Form II implementation
        output = np.zeros_like(audio)
        for i in range(len(audio)):
            w = audio[i] - self.a1 * self.z1 - self.a2 * self.z2
            output[i] = self.b0 * w + self.b1 * self.z1 + self.b2 * self.z2
            self.z2 = self.z1
            self.z1 = w

        return output


class DelayEffect:
    """Simple delay/echo effect for karaoke"""

    def __init__(self, samplerate: int, delay_ms: float = 300, feedback: float = 0.4):
        self.samplerate = samplerate
        self.delay_ms = delay_ms
        self.feedback = feedback
        buffer_size = int(samplerate * delay_ms / 1000)
        self.buffer = np.zeros(buffer_size, dtype=np.float32)
        self.write_pos = 0

    def process(self, audio: np.ndarray, mix: float = 0.0) -> np.ndarray:
        """Process audio with echo effect"""
        if mix < 0.01:
            return audio  # Bypass if mix is very low

        output = np.zeros_like(audio)
        for i in range(len(audio)):
            delayed = self.buffer[self.write_pos]
            output[i] = audio[i] + delayed * mix
            self.buffer[self.write_pos] = audio[i] + delayed * self.feedback
            self.write_pos = (self.write_pos + 1) % len(self.buffer)

        return output


class ReverbEffect:
    """Lightweight reverb using Schroeder design (4 comb filters + 2 allpass)"""

    def __init__(self, samplerate: int):
        self.samplerate = samplerate
        # Comb filter delays (in samples) - prime numbers for diffusion
        comb_delays = [int(samplerate * d / 1000) for d in [29.7, 37.1, 41.1, 43.7]]
        self.comb_buffers = [np.zeros(d, dtype=np.float32) for d in comb_delays]
        self.comb_positions = [0] * 4
        self.comb_feedback = 0.7

        # Allpass filter delays
        allpass_delays = [int(samplerate * d / 1000) for d in [5, 1.7]]
        self.allpass_buffers = [np.zeros(d, dtype=np.float32) for d in allpass_delays]
        self.allpass_positions = [0] * 2
        self.allpass_feedback = 0.5

    def process(self, audio: np.ndarray, mix: float = 0.0) -> np.ndarray:
        """Process audio with reverb effect"""
        if mix < 0.01:
            return audio  # Bypass if mix is very low

        # Process through comb filters
        comb_sum = np.zeros(len(audio), dtype=np.float32)
        for buf_idx in range(4):
            buf = self.comb_buffers[buf_idx]
            pos = self.comb_positions[buf_idx]
            for i in range(len(audio)):
                delayed = buf[pos]
                comb_sum[i] += delayed
                buf[pos] = audio[i] + delayed * self.comb_feedback
                pos = (pos + 1) % len(buf)
            self.comb_positions[buf_idx] = pos

        comb_sum /= 4  # Average the comb filters

        # Process through allpass filters
        allpass_out = comb_sum.copy()
        for buf_idx in range(2):
            buf = self.allpass_buffers[buf_idx]
            pos = self.allpass_positions[buf_idx]
            temp = np.zeros(len(audio), dtype=np.float32)
            for i in range(len(audio)):
                delayed = buf[pos]
                temp[i] = -allpass_out[i] * self.allpass_feedback + delayed
                buf[pos] = allpass_out[i] + temp[i] * self.allpass_feedback
                pos = (pos + 1) % len(buf)
            allpass_out = temp
            self.allpass_positions[buf_idx] = pos

        # Mix wet and dry signals
        return audio * (1 - mix) + allpass_out * mix


class InputEffects:
    """Container for all effects on a single input"""

    def __init__(self, samplerate: int):
        self.bass_filter = BiquadFilter(samplerate, "lowshelf", freq=100, gain_db=0)
        self.treble_filter = BiquadFilter(samplerate, "highshelf", freq=8000, gain_db=0)
        self.reverb = ReverbEffect(samplerate)
        self.echo = DelayEffect(samplerate, delay_ms=300, feedback=0.4)

        # Effect parameters
        self.bass_db = 0.0
        self.treble_db = 0.0
        self.reverb_mix = 0.0
        self.echo_mix = 0.0

    def set_bass(self, db: float):
        self.bass_db = np.clip(db, -12, 12)
        self.bass_filter.set_gain(self.bass_db)

    def set_treble(self, db: float):
        self.treble_db = np.clip(db, -12, 12)
        self.treble_filter.set_gain(self.treble_db)

    def set_reverb(self, mix: float):
        self.reverb_mix = np.clip(mix, 0, 1)

    def set_echo(self, mix: float):
        self.echo_mix = np.clip(mix, 0, 1)

    def has_effects_enabled(self) -> bool:
        """Check if any effects are actually active"""
        return (abs(self.bass_db) > 0.1 or
                abs(self.treble_db) > 0.1 or
                self.reverb_mix > 0.01 or
                self.echo_mix > 0.01)

    def process(self, audio: np.ndarray) -> np.ndarray:
        """Process audio through all effects in chain"""
        # Skip processing entirely if no effects are enabled (performance optimization)
        if not self.has_effects_enabled():
            return audio

        # EQ (only if needed)
        if abs(self.bass_db) > 0.1:
            audio = self.bass_filter.process(audio)
        if abs(self.treble_db) > 0.1:
            audio = self.treble_filter.process(audio)

        # Time-based effects (only if needed)
        if self.echo_mix > 0.01:
            audio = self.echo.process(audio, self.echo_mix)
        if self.reverb_mix > 0.01:
            audio = self.reverb.process(audio, self.reverb_mix)

        return audio


class LiveMonitor:
    """
    Manages live audio monitoring with multiple microphone inputs.
    Each mic can have independent gain control and effects processing.
    """

    def __init__(
        self,
        samplerate: int = 48000,
        blocksize: int = 256,
        latency: float = 0.03,
        in_channels: int = 1,
        out_channels: int = 2,
        limiter: float = 0.98,
    ):
        """
        Initialize the LiveMonitor.

        Args:
            samplerate: Audio sample rate in Hz
            blocksize: Audio block size in frames (0 = driver decides)
            latency: Target latency in seconds
            in_channels: Number of input channels per mic (1 for mono, 2 for stereo)
            out_channels: Number of output channels (1 for mono, 2 for stereo)
            limiter: Hard-clip limit (0.0-1.0) to prevent distortion
        """
        self.samplerate = samplerate
        self.blocksize = blocksize if blocksize > 0 else None
        self.latency = latency
        self.in_channels = in_channels
        self.out_channels = out_channels
        self.limiter = limiter

        # Track active input streams
        self.input_streams: Dict[int, sd.InputStream] = {}
        self.input_queues: Dict[int, queue.Queue] = {}
        self.input_gains: Dict[int, float] = {}
        self.input_effects: Dict[int, InputEffects] = {}

        # Master effects
        self.master_reverb = ReverbEffect(samplerate)
        self.master_echo = DelayEffect(samplerate, delay_ms=300, feedback=0.4)
        self.master_reverb_mix = 0.0
        self.master_echo_mix = 0.0

        # Output stream
        self.output_stream: Optional[sd.OutputStream] = None
        self.output_device_index: Optional[int] = None

        # Thread safety
        self.lock = threading.Lock()
        self.is_running = False

        logging.info("LiveMonitor initialized with effects support")

    def get_available_devices(self) -> Dict[str, List[Dict]]:
        """
        Get lists of available input and output audio devices.

        Returns:
            Dict with 'input' and 'output' keys, each containing a list of device info dicts
        """
        devices = sd.query_devices()
        hostapis = sd.query_hostapis()

        def ha_name(i):
            try:
                return hostapis[i]["name"]
            except:
                return "Unknown"

        in_devs = []
        out_devs = []

        for idx, d in enumerate(devices):
            device_info = {
                "index": idx,
                "name": d["name"],
                "hostapi": ha_name(d["hostapi"]),
                "max_input_channels": d["max_input_channels"],
                "max_output_channels": d["max_output_channels"],
            }

            if d["max_input_channels"] > 0:
                in_devs.append(device_info)
            if d["max_output_channels"] > 0:
                out_devs.append(device_info)

        return {"input": in_devs, "output": out_devs}

    def add_input(self, device_index: int, gain: float = 1.0) -> bool:
        """
        Add a microphone input to the monitor.

        Args:
            device_index: The sounddevice index of the input device
            gain: Initial gain level for this input (0.0-10.0, default 1.0)

        Returns:
            True if successful, False otherwise
        """
        with self.lock:
            if device_index in self.input_streams:
                logging.warning(f"Input device {device_index} already added")
                return False

            try:
                # Create queue for this input
                q = queue.Queue(maxsize=4)
                self.input_queues[device_index] = q
                self.input_gains[device_index] = gain
                self.input_effects[device_index] = InputEffects(self.samplerate)

                # Create callback for this input
                def make_callback(queue_ref):
                    def callback(indata, frames, time, status):
                        if status:
                            logging.debug(f"Input {device_index} status: {status}")
                        try:
                            queue_ref.put_nowait(indata.copy())
                        except queue.Full:
                            # Drop oldest frame if queue is full
                            try:
                                queue_ref.get_nowait()
                            except queue.Empty:
                                pass
                            queue_ref.put_nowait(indata.copy())
                    return callback

                # Create input stream
                stream = sd.InputStream(
                    samplerate=self.samplerate,
                    blocksize=self.blocksize,
                    channels=self.in_channels,
                    dtype="float32",
                    latency=self.latency,
                    device=device_index,
                    callback=make_callback(q),
                )

                self.input_streams[device_index] = stream

                # Start the stream if monitoring is already running
                if self.is_running:
                    stream.start()

                logging.info(f"Added input device {device_index} with gain {gain}")
                return True

            except Exception as e:
                logging.error(f"Failed to add input device {device_index}: {e}")
                # Clean up on failure
                if device_index in self.input_queues:
                    del self.input_queues[device_index]
                if device_index in self.input_gains:
                    del self.input_gains[device_index]
                if device_index in self.input_effects:
                    del self.input_effects[device_index]
                return False

    def remove_input(self, device_index: int) -> bool:
        """
        Remove a microphone input from the monitor.

        Args:
            device_index: The sounddevice index of the input device to remove

        Returns:
            True if successful, False otherwise
        """
        with self.lock:
            if device_index not in self.input_streams:
                logging.warning(f"Input device {device_index} not found")
                return False

            try:
                # Stop and close the stream
                stream = self.input_streams[device_index]
                stream.stop()
                stream.close()

                # Clean up
                del self.input_streams[device_index]
                del self.input_queues[device_index]
                del self.input_gains[device_index]
                del self.input_effects[device_index]

                logging.info(f"Removed input device {device_index}")
                return True

            except Exception as e:
                logging.error(f"Failed to remove input device {device_index}: {e}")
                return False

    def set_input_gain(self, device_index: int, gain: float) -> bool:
        """Set the gain level for a specific input."""
        with self.lock:
            if device_index not in self.input_gains:
                logging.warning(f"Input device {device_index} not found")
                return False

            gain = max(0.0, min(10.0, gain))
            self.input_gains[device_index] = gain
            logging.debug(f"Set input {device_index} gain to {gain}")
            return True

    def set_input_bass(self, device_index: int, db: float) -> bool:
        """Set bass level for a specific input (-12 to +12 dB)."""
        with self.lock:
            if device_index not in self.input_effects:
                return False
            self.input_effects[device_index].set_bass(db)
            return True

    def set_input_treble(self, device_index: int, db: float) -> bool:
        """Set treble level for a specific input (-12 to +12 dB)."""
        with self.lock:
            if device_index not in self.input_effects:
                return False
            self.input_effects[device_index].set_treble(db)
            return True

    def set_input_reverb(self, device_index: int, mix: float) -> bool:
        """Set reverb mix for a specific input (0.0 to 1.0)."""
        with self.lock:
            if device_index not in self.input_effects:
                return False
            self.input_effects[device_index].set_reverb(mix)
            return True

    def set_input_echo(self, device_index: int, mix: float) -> bool:
        """Set echo mix for a specific input (0.0 to 1.0)."""
        with self.lock:
            if device_index not in self.input_effects:
                return False
            self.input_effects[device_index].set_echo(mix)
            return True

    def set_master_reverb(self, mix: float) -> bool:
        """Set master reverb mix (0.0 to 1.0)."""
        self.master_reverb_mix = np.clip(mix, 0, 1)
        return True

    def set_master_echo(self, mix: float) -> bool:
        """Set master echo mix (0.0 to 1.0)."""
        self.master_echo_mix = np.clip(mix, 0, 1)
        return True

    def get_input_gain(self, device_index: int) -> Optional[float]:
        """Get the current gain level for a specific input."""
        return self.input_gains.get(device_index)

    def get_input_effects_settings(self, device_index: int) -> Optional[Dict]:
        """Get all effect settings for a specific input."""
        if device_index not in self.input_effects:
            return None
        effects = self.input_effects[device_index]
        return {
            "bass": effects.bass_db,
            "treble": effects.treble_db,
            "reverb": effects.reverb_mix,
            "echo": effects.echo_mix,
        }

    def get_active_inputs(self) -> List[Dict]:
        """Get list of currently active inputs with their settings."""
        with self.lock:
            result = []
            for idx, gain in self.input_gains.items():
                input_info = {"device_index": idx, "gain": gain}
                effects_settings = self.get_input_effects_settings(idx)
                if effects_settings:
                    input_info.update(effects_settings)
                result.append(input_info)
            return result

    def set_output_device(self, device_index: int) -> bool:
        """Set the output device for monitoring."""
        with self.lock:
            was_running = self.is_running
            if was_running:
                self._stop_output()

            self.output_device_index = device_index

            if was_running:
                return self._start_output()

            return True

    def _start_output(self) -> bool:
        """Internal method to start the output stream."""
        if self.output_stream is not None:
            return True

        if self.output_device_index is None:
            logging.error("No output device set")
            return False

        try:
            def output_callback(outdata, frames, time, status):
                if status:
                    logging.debug(f"Output status: {status}")

                # Collect audio from all input queues
                blocks = []
                device_indices = list(self.input_queues.keys())

                for idx in device_indices:
                    q = self.input_queues[idx]
                    try:
                        block = q.get_nowait()
                    except queue.Empty:
                        block = np.zeros((frames, self.in_channels), dtype=np.float32)

                    # Apply per-input effects (only if effects are enabled)
                    if idx in self.input_effects and self.input_effects[idx].has_effects_enabled():
                        # Process each channel
                        for ch in range(block.shape[1]):
                            block[:, ch] = self.input_effects[idx].process(block[:, ch])

                    # Apply per-input gain
                    gain = self.input_gains.get(idx, 1.0)
                    block *= gain

                    blocks.append(block)

                if blocks:
                    stack = np.stack(blocks, axis=0)
                    mix = np.sum(stack, axis=0)
                else:
                    mix = np.zeros((frames, self.in_channels), dtype=np.float32)

                # Apply master effects (only if enabled)
                if self.master_echo_mix > 0.01 or self.master_reverb_mix > 0.01:
                    for ch in range(mix.shape[1]):
                        if self.master_echo_mix > 0.01:
                            mix[:, ch] = self.master_echo.process(mix[:, ch], self.master_echo_mix)
                        if self.master_reverb_mix > 0.01:
                            mix[:, ch] = self.master_reverb.process(mix[:, ch], self.master_reverb_mix)

                # Handle channel conversion
                if self.out_channels == 2 and mix.shape[1] == 1:
                    mix = np.repeat(mix, 2, axis=1)
                elif self.out_channels == 1 and mix.shape[1] == 2:
                    mix = np.mean(mix, axis=1, keepdims=True)

                # Apply limiter
                np.clip(mix, -self.limiter, self.limiter, out=mix)

                outdata[:] = mix

            self.output_stream = sd.OutputStream(
                samplerate=self.samplerate,
                blocksize=self.blocksize,
                channels=self.out_channels,
                dtype="float32",
                latency=self.latency,
                device=self.output_device_index,
                callback=output_callback,
            )

            self.output_stream.start()
            logging.info(f"Output stream started on device {self.output_device_index}")
            return True

        except Exception as e:
            logging.error(f"Failed to start output stream: {e}")
            self.output_stream = None
            return False

    def _stop_output(self):
        """Internal method to stop the output stream."""
        if self.output_stream is not None:
            try:
                self.output_stream.stop()
                self.output_stream.close()
            except Exception as e:
                logging.error(f"Error stopping output stream: {e}")
            finally:
                self.output_stream = None

    def start(self) -> bool:
        """Start live monitoring."""
        with self.lock:
            if self.is_running:
                logging.warning("LiveMonitor already running")
                return False

            if not self.input_streams:
                logging.error("No input devices added")
                return False

            if self.output_device_index is None:
                logging.error("No output device set")
                return False

            try:
                for stream in self.input_streams.values():
                    stream.start()

                if not self._start_output():
                    for stream in self.input_streams.values():
                        stream.stop()
                    return False

                self.is_running = True
                logging.info("LiveMonitor started")
                return True

            except Exception as e:
                logging.error(f"Failed to start LiveMonitor: {e}")
                return False

    def stop(self) -> bool:
        """Stop live monitoring."""
        with self.lock:
            if not self.is_running:
                logging.warning("LiveMonitor not running")
                return False

            try:
                self._stop_output()

                for stream in self.input_streams.values():
                    stream.stop()

                self.is_running = False
                logging.info("LiveMonitor stopped")
                return True

            except Exception as e:
                logging.error(f"Failed to stop LiveMonitor: {e}")
                return False

    def cleanup(self):
        """Clean up all resources. Call this when shutting down."""
        with self.lock:
            if self.is_running:
                self.stop()

            for device_index in list(self.input_streams.keys()):
                try:
                    stream = self.input_streams[device_index]
                    stream.close()
                except Exception as e:
                    logging.error(f"Error closing input stream {device_index}: {e}")

            self.input_streams.clear()
            self.input_queues.clear()
            self.input_gains.clear()
            self.input_effects.clear()

            logging.info("LiveMonitor cleaned up")
