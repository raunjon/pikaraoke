import flask_babel
from flask import Blueprint, render_template

from pikaraoke.lib.current_app import get_karaoke_instance, get_site_name, is_admin

_ = flask_babel.gettext


home_bp = Blueprint("home", __name__)


@home_bp.route("/")
def home():
    k = get_karaoke_instance()
    site_name = get_site_name()

    # Get microphone settings
    mic_status = k.get_mic_monitoring_status()

    return render_template(
        "home.html",
        site_title=site_name,
        title="Home",
        transpose_value=k.now_playing_transpose,
        admin=is_admin(),
        is_transpose_enabled=k.is_transpose_enabled,
        # Microphone data
        mic_monitoring_enabled=mic_status.get('enabled', False),
        mic1_volume=mic_status.get('mic1_volume', 1.0),
        mic2_volume=mic_status.get('mic2_volume', 1.0),
    )
