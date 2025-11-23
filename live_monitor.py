#!/usr/bin/env python3
# Python 3.10+
import sys, queue
import numpy as np
import sounddevice as sd

def print_header(title: str):
    print("\n" + "="*len(title))
    print(title)
    print("="*len(title))

def list_devices():
    devices = sd.query_devices()
    hostapis = sd.query_hostapis()
    def ha_name(i):
        try: return hostapis[i]["name"]
        except: return "?"
    in_devs, out_devs = [], []
    for idx, d in enumerate(devices):
        caps = []
        if d["max_input_channels"] > 0: caps.append(f"in:{d['max_input_channels']}")
        if d["max_output_channels"] > 0: caps.append(f"out:{d['max_output_channels']}")
        line = f"[{idx:>2}] {d['name']}  (hostapi: {ha_name(d['hostapi'])}, {', '.join(caps) or 'no I/O'})"
        if d["max_input_channels"] > 0: in_devs.append((idx, line))
        if d["max_output_channels"] > 0: out_devs.append((idx, line))
    return in_devs, out_devs

def prompt_multi_indices(prompt: str, valid_indices: set[int]) -> list[int]:
    while True:
        s = input(prompt).strip()
        try:
            parts = [p.strip() for p in s.split(",")] if s else []
            if not parts:
                print("Please enter at least one index (e.g. 2,3).")
                continue
            result = []
            for p in parts:
                i = int(p)
                if i not in valid_indices:
                    raise ValueError(f"Index {i} not in the list.")
                result.append(i)
            # de-dupe, keep order
            seen, ordered = set(), []
            for i in result:
                if i not in seen:
                    ordered.append(i)
                    seen.add(i)
            return ordered
        except Exception as e:
            print(f"Invalid input: {e}")

def prompt_single_index(prompt: str, valid_indices: set[int]) -> int:
    while True:
        s = input(prompt).strip()
        try:
            i = int(s)
            if i not in valid_indices:
                raise ValueError(f"Index {i} not in the list.")
            return i
        except Exception as e:
            print(f"Invalid input: {e}")

def prompt_float(prompt: str, default: float, minv=None, maxv=None) -> float:
    while True:
        s = input(f"{prompt} [{default}]: ").strip()
        if not s:
            return default
        try:
            v = float(s)
            if minv is not None and v < minv: raise ValueError(f"min {minv}")
            if maxv is not None and v > maxv: raise ValueError(f"max {maxv}")
            return v
        except Exception as e:
            print(f"Invalid number: {e}")

def prompt_int(prompt: str, default: int, minv=None, maxv=None) -> int:
    while True:
        s = input(f"{prompt} [{default}]: ").strip()
        if not s:
            return default
        try:
            v = int(s)
            if minv is not None and v < minv: raise ValueError(f"min {minv}")
            if maxv is not None and v > maxv: raise ValueError(f"max {maxv}")
            return v
        except Exception as e:
            print(f"Invalid integer: {e}")

def choose_devices():
    print_header("Audio Device Selection")
    in_list, out_list = list_devices()

    if not in_list:
        print("No input (microphone) devices found.")
        sys.exit(1)
    if not out_list:
        print("No output (speaker/headphone) devices found.")
        sys.exit(1)

    print("\nInput devices:")
    for idx, line in in_list:
        print(line)
    in_indices = prompt_multi_indices(
        "\nEnter mic indices (comma-separated, e.g. 2,3): ",
        valid_indices={i for i,_ in in_list}
    )

    print("\nOutput devices:")
    for idx, line in out_list:
        print(line)
    out_index = prompt_single_index(
        "\nEnter output device index: ",
        valid_indices={i for i,_ in out_list}
    )

    return in_indices, out_index

def main():
    print_header("Multi-Mic Live Monitor (Python 3.10)")
    # Step 1: choose devices
    in_indices, out_index = choose_devices()

    # Step 2: stream parameters
    print_header("Stream Settings")
    samplerate = prompt_int("Sample rate (Hz)", default=48000, minv=8000)
    blocksize  = prompt_int("Blocksize (frames, 0=driver decides)", default=256, minv=0)
    latency    = prompt_float("Target latency (seconds)", default=0.03, minv=0.001)
    in_channels = prompt_int("Input channels per mic", default=1, minv=1, maxv=2)
    out_channels = prompt_int("Output channels", default=2, minv=1, maxv=2)
    limiter = prompt_float("Hard-clip limit (0.0-1.0)", default=0.98, minv=0.1, maxv=1.0)

    print_header("Per-Mic Gain")
    gains = []
    for i in in_indices:
        g = prompt_float(f"Gain for mic [{i}]", default=1.0, minv=0.1, maxv=10.0)
        gains.append(g)

    # Step 3: build streams
    print_header("Starting audio… Press Ctrl+C to stop.")
    queues = [queue.Queue(maxsize=4) for _ in in_indices]

    def make_in_cb(q):
        def _cb(indata, frames, time, status):
            if status:
                print("Input status:", status, flush=True)
            try:
                q.put_nowait(indata.copy())
            except queue.Full:
                try: q.get_nowait()
                except queue.Empty: pass
                q.put_nowait(indata.copy())
        return _cb

    in_streams = []
    for idx, q in zip(in_indices, queues):
        s = sd.InputStream(
            samplerate=samplerate,
            blocksize=blocksize if blocksize > 0 else None,
            channels=in_channels,
            dtype="float32",
            latency=latency,
            device=idx,
            callback=make_in_cb(q),
        )
        in_streams.append(s)

    gains_arr = np.array(gains, dtype=np.float32)[:, None, None]  # (M,1,1)
    clip = float(limiter)

    def out_cb(outdata, frames, time, status):
        if status:
            print("Output status:", status, flush=True)
        blocks = []
        for q in queues:
            try:
                b = q.get_nowait()
            except queue.Empty:
                b = np.zeros((frames, in_channels), dtype=np.float32)
            blocks.append(b)

        if blocks:
            stack = np.stack(blocks, axis=0)  # (M, F, C)
            stack *= gains_arr  # per-mic gain
            mix = np.sum(stack, axis=0)       # (F, C)
        else:
            mix = np.zeros((frames, in_channels), dtype=np.float32)

        # If output expects stereo but input is mono, duplicate; or downmix otherwise
        if out_channels == 2 and mix.shape[1] == 1:
            mix = np.repeat(mix, 2, axis=1)
        elif out_channels == 1 and mix.shape[1] == 2:
            mix = np.mean(mix, axis=1, keepdims=True)

        # Ensure shape matches outdata
        if mix.shape[1] != outdata.shape[1]:
            # Final safeguard: resize channels
            if outdata.shape[1] == 1:
                mix = np.mean(mix, axis=1, keepdims=True)
            else:
                mix = np.repeat(np.mean(mix, axis=1, keepdims=True), outdata.shape[1], axis=1)

        np.clip(mix, -clip, clip, out=mix)
        outdata[:] = mix

    out_stream = sd.OutputStream(
        samplerate=samplerate,
        blocksize=blocksize if blocksize > 0 else None,
        channels=out_channels,
        dtype="float32",
        latency=latency,
        device=out_index,
        callback=out_cb,
    )

    try:
        for s in in_streams: s.start()
        with out_stream:
            sd.sleep(10**9)
    except KeyboardInterrupt:
        print("\nStopping…")
    finally:
        for s in in_streams:
            try: s.stop(); s.close()
            except: pass
        try: out_stream.stop(); out_stream.close()
        except: pass

if __name__ == "__main__":
    # Basic check for Python version
    if sys.version_info < (3,10):
        print("Please run with Python 3.10+")
        sys.exit(1)
    main()
