import flask_babel
from flask import Blueprint, redirect, request, url_for

from pikaraoke.lib.current_app import broadcast_event, get_karaoke_instance

_ = flask_babel.gettext


controller_bp = Blueprint("controller", __name__)


@controller_bp.route("/skip")
def skip():
    k = get_karaoke_instance()
    broadcast_event("skip", "user command")
    k.skip()
    return redirect(url_for("home.home"))


@controller_bp.route("/pause")
def pause():
    k = get_karaoke_instance()
    if k.is_paused:
        broadcast_event("play")
    else:
        broadcast_event("pause")
    k.pause()
    return redirect(url_for("home.home"))


@controller_bp.route("/transpose/<semitones>", methods=["GET"])
def transpose(semitones):
    k = get_karaoke_instance()
    broadcast_event("skip", "transpose current")
    k.transpose_current(int(semitones))
    return redirect(url_for("home.home"))


@controller_bp.route("/restart")
def restart():
    k = get_karaoke_instance()
    broadcast_event("restart")
    k.restart()
    return redirect(url_for("home.home"))


@controller_bp.route("/volume/<volume>")
def volume(volume):
    k = get_karaoke_instance()
    broadcast_event("volume", volume)
    k.volume_change(float(volume))
    return redirect(url_for("home.home"))


@controller_bp.route("/vol_up")
def vol_up():
    k = get_karaoke_instance()
    broadcast_event("volume", "up")
    k.vol_up()
    return redirect(url_for("home.home"))


@controller_bp.route("/vol_down")
def vol_down():
    k = get_karaoke_instance()
    broadcast_event("volume", "down")
    k.vol_down()
    return redirect(url_for("home.home"))


# ======== Live Monitor Routes ========


@controller_bp.route("/live_monitor/devices", methods=["GET"])
def live_monitor_devices():
    """Get available audio input and output devices."""
    from flask import jsonify
    k = get_karaoke_instance()
    devices = k.get_live_monitor_devices()
    return jsonify(devices)


@controller_bp.route("/live_monitor/add_input/<int:device_index>", methods=["POST"])
def live_monitor_add_input(device_index):
    """Add a microphone input to live monitoring."""
    from flask import jsonify
    k = get_karaoke_instance()
    gain = request.args.get("gain", default=1.0, type=float)
    success = k.live_monitor_add_input(device_index, gain)
    broadcast_event("live_monitor_update")
    return jsonify({"success": success})


@controller_bp.route("/live_monitor/remove_input/<int:device_index>", methods=["POST"])
def live_monitor_remove_input(device_index):
    """Remove a microphone input from live monitoring."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_remove_input(device_index)
    broadcast_event("live_monitor_update")
    return jsonify({"success": success})


@controller_bp.route("/live_monitor/set_gain/<int:device_index>/<gain>", methods=["POST"])
def live_monitor_set_gain(device_index, gain):
    """Set the gain for a specific microphone input."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_set_input_gain(device_index, float(gain))
    broadcast_event("live_monitor_gain", {"device": device_index, "gain": gain})
    return jsonify({"success": success})


@controller_bp.route("/live_monitor/set_output/<int:device_index>", methods=["POST"])
def live_monitor_set_output(device_index):
    """Set the output device for live monitoring."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_set_output(device_index)
    broadcast_event("live_monitor_update")
    return jsonify({"success": success})


@controller_bp.route("/live_monitor/start", methods=["POST"])
def live_monitor_start():
    """Start live monitoring."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_start()
    broadcast_event("live_monitor_start")
    return jsonify({"success": success})


@controller_bp.route("/live_monitor/stop", methods=["POST"])
def live_monitor_stop():
    """Stop live monitoring."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_stop()
    broadcast_event("live_monitor_stop")
    return jsonify({"success": success})


@controller_bp.route("/live_monitor/toggle", methods=["POST"])
def live_monitor_toggle():
    """Toggle live monitoring on/off."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_toggle()
    broadcast_event("live_monitor_toggle")
    return jsonify({"success": success, "enabled": k.live_monitor_enabled})


# ======== Per-Input Effects Routes ========


@controller_bp.route("/live_monitor/set_input_bass/<int:device_index>/<bass>", methods=["POST"])
def live_monitor_set_input_bass(device_index, bass):
    """Set bass level for a specific input (-12 to +12 dB)."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_set_input_bass(device_index, float(bass))
    return jsonify({"success": success})


@controller_bp.route("/live_monitor/set_input_treble/<int:device_index>/<treble>", methods=["POST"])
def live_monitor_set_input_treble(device_index, treble):
    """Set treble level for a specific input (-12 to +12 dB)."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_set_input_treble(device_index, float(treble))
    return jsonify({"success": success})


@controller_bp.route("/live_monitor/set_input_reverb/<int:device_index>/<mix>", methods=["POST"])
def live_monitor_set_input_reverb(device_index, mix):
    """Set reverb mix for a specific input (0.0 to 1.0)."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_set_input_reverb(device_index, float(mix))
    return jsonify({"success": success})


@controller_bp.route("/live_monitor/set_input_echo/<int:device_index>/<mix>", methods=["POST"])
def live_monitor_set_input_echo(device_index, mix):
    """Set echo mix for a specific input (0.0 to 1.0)."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_set_input_echo(device_index, float(mix))
    return jsonify({"success": success})


# ======== Master Effects Routes ========


@controller_bp.route("/live_monitor/set_master_reverb/<mix>", methods=["POST"])
def live_monitor_set_master_reverb(mix):
    """Set master reverb mix (0.0 to 1.0)."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_set_master_reverb(float(mix))
    broadcast_event("live_monitor_master_effects")
    return jsonify({"success": success})


@controller_bp.route("/live_monitor/set_master_echo/<mix>", methods=["POST"])
def live_monitor_set_master_echo(mix):
    """Set master echo mix (0.0 to 1.0)."""
    from flask import jsonify
    k = get_karaoke_instance()
    success = k.live_monitor_set_master_echo(float(mix))
    broadcast_event("live_monitor_master_effects")
    return jsonify({"success": success})
