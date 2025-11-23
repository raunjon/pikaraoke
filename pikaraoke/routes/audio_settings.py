import flask_babel
from flask import Blueprint, flash, jsonify, redirect, request, url_for

from pikaraoke.lib.current_app import get_karaoke_instance, is_admin

audio_settings_bp = Blueprint("audio_settings", __name__)

_ = flask_babel.gettext


@audio_settings_bp.route("/audio/devices", methods=["GET"])
def get_audio_devices():
    """Get available audio input and output devices."""
    k = get_karaoke_instance()

    input_devices = k.get_audio_input_devices()
    output_devices = k.get_audio_output_devices()

    return jsonify({
        "input_devices": input_devices,
        "output_devices": output_devices,
        "current_settings": {
            "mic1_device": k.mic1_device,
            "mic2_device": k.mic2_device,
            "mic1_volume": k.mic1_volume,
            "mic2_volume": k.mic2_volume,
            "output_device": k.mic_output_device,
            "monitoring_enabled": k.mic_monitoring_enabled
        }
    })


@audio_settings_bp.route("/audio/mic/<int:mic_number>/device", methods=["POST"])
def set_mic_device(mic_number):
    """Set microphone device."""
    k = get_karaoke_instance()

    if not is_admin():
        return jsonify({"success": False, "error": "Admin permission required"}), 403

    if mic_number not in [1, 2]:
        return jsonify({"success": False, "error": "Invalid mic number"}), 400

    data = request.get_json()
    device_id = data.get("device_id")

    # Convert to int or None
    if device_id == "" or device_id is None:
        device_id = None
    else:
        try:
            device_id = int(device_id)
        except (ValueError, TypeError):
            return jsonify({"success": False, "error": "Invalid device ID"}), 400

    k.set_mic_device(mic_number, device_id)

    return jsonify({
        "success": True,
        "mic_number": mic_number,
        "device_id": device_id
    })


@audio_settings_bp.route("/audio/mic/<int:mic_number>/volume", methods=["POST"])
def set_mic_volume(mic_number):
    """Set microphone volume."""
    k = get_karaoke_instance()

    if not is_admin():
        return jsonify({"success": False, "error": "Admin permission required"}), 403

    if mic_number not in [1, 2]:
        return jsonify({"success": False, "error": "Invalid mic number"}), 400

    data = request.get_json()

    try:
        volume = float(data.get("volume", 1.0))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid volume value"}), 400

    k.set_mic_volume(mic_number, volume)

    return jsonify({
        "success": True,
        "mic_number": mic_number,
        "volume": volume
    })


@audio_settings_bp.route("/audio/output", methods=["POST"])
def set_output_device():
    """Set output device for microphone monitoring."""
    k = get_karaoke_instance()

    if not is_admin():
        return jsonify({"success": False, "error": "Admin permission required"}), 403

    data = request.get_json()
    device_id = data.get("device_id")

    # Convert to int or None
    if device_id == "" or device_id is None:
        device_id = None
    else:
        try:
            device_id = int(device_id)
        except (ValueError, TypeError):
            return jsonify({"success": False, "error": "Invalid device ID"}), 400

    k.set_mic_output_device(device_id)

    return jsonify({
        "success": True,
        "device_id": device_id
    })


@audio_settings_bp.route("/audio/monitoring/toggle", methods=["POST"])
def toggle_monitoring():
    """Toggle microphone monitoring on/off."""
    k = get_karaoke_instance()

    if not is_admin():
        return jsonify({"success": False, "error": "Admin permission required"}), 403

    enabled = k.toggle_mic_monitoring()

    return jsonify({
        "success": True,
        "enabled": enabled
    })


@audio_settings_bp.route("/audio/monitoring/status", methods=["GET"])
def get_monitoring_status():
    """Get microphone monitoring status."""
    k = get_karaoke_instance()

    status = k.get_mic_monitoring_status()

    return jsonify(status)


@audio_settings_bp.route("/audio/settings/blocksize", methods=["POST"])
def set_blocksize():
    """Set audio block size (auto-restarts monitoring if enabled)."""
    k = get_karaoke_instance()

    if not is_admin():
        return jsonify({"success": False, "error": "Admin permission required"}), 403

    data = request.get_json()

    try:
        blocksize = int(data.get("blocksize", 1024))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid blocksize value"}), 400

    k.set_mic_blocksize(blocksize)

    return jsonify({
        "success": True,
        "blocksize": blocksize,
        "restarted": k.mic_monitoring_enabled
    })


@audio_settings_bp.route("/audio/settings/samplerate", methods=["POST"])
def set_samplerate():
    """Set audio sample rate (auto-restarts monitoring if enabled)."""
    k = get_karaoke_instance()

    if not is_admin():
        return jsonify({"success": False, "error": "Admin permission required"}), 403

    data = request.get_json()

    try:
        samplerate = int(data.get("samplerate", 48000))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid samplerate value"}), 400

    k.set_mic_samplerate(samplerate)

    return jsonify({
        "success": True,
        "samplerate": samplerate,
        "restarted": k.mic_monitoring_enabled
    })


@audio_settings_bp.route("/audio/settings/latency", methods=["POST"])
def set_latency():
    """Set audio latency (auto-restarts monitoring if enabled)."""
    k = get_karaoke_instance()

    if not is_admin():
        return jsonify({"success": False, "error": "Admin permission required"}), 403

    data = request.get_json()

    try:
        latency = float(data.get("latency", 0.05))
    except (ValueError, TypeError):
        return jsonify({"success": False, "error": "Invalid latency value"}), 400

    k.set_mic_latency(latency)

    return jsonify({
        "success": True,
        "latency": latency,
        "restarted": k.mic_monitoring_enabled
    })
