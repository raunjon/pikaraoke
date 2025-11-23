import flask_babel
from flask import Blueprint, render_template

from pikaraoke.lib.current_app import get_karaoke_instance, get_site_name

_ = flask_babel.gettext


downloads_bp = Blueprint("downloads", __name__)


@downloads_bp.route("/downloads")
def downloads():
    k = get_karaoke_instance()
    site_name = get_site_name()

    return render_template(
        "downloads.html",
        site_title=site_name,
        title="Downloads",
    )
