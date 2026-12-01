"""SpinSense web application (Flask)."""
import os
import shutil
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

from flask import Flask, jsonify, render_template, request

import config
from spinsense.monitor import Monitor

READ_ERRORS = (ValueError, KeyError, IndexError)


def create_app(model_path=config.MODEL_PATH):
    app = Flask(__name__)
    monitor = Monitor(model_path)
    app.config["MONITOR"] = monitor

    def uploaded_file():
        file = request.files.get("file")
        if file is None or not file.filename:
            raise ValueError("Choose a CSV file first.")
        return file

    @app.get("/")
    def index():
        return render_template("index.html", min_seconds=config.MIN_CALIBRATION_SECONDS)

    @app.get("/api/state")
    def get_state():
        return jsonify(monitor.state())

    @app.post("/api/calibrate")
    def calibrate():
        try:
            file = uploaded_file()
            monitor.calibrate(file.stream, file.filename)
        except READ_ERRORS as error:
            return jsonify(error=str(error)), 400
        return jsonify(monitor.state())

    @app.post("/api/recording")
    def load_recording():
        try:
            file = uploaded_file()
            monitor.use_recording(file.stream, file.filename)
        except READ_ERRORS as error:
            return jsonify(error=f"Could not read this file: {error}"), 400
        return jsonify(monitor.state())

    @app.post("/api/step")
    def step():
        try:
            return jsonify(monitor.step())
        except RuntimeError as error:
            return jsonify(error=str(error)), 409

    @app.post("/api/reset")
    def reset():
        monitor.clear()
        return jsonify(monitor.state())

    return app


CHROME_PATHS = [
    Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
]


def open_in_browser(url):
    """Open the dashboard in Chrome if installed, otherwise the system default browser.

    Bypasses editor-provided browsers (such as the VS Code BROWSER variable).
    """
    if sys.platform == "win32":
        chrome = next((path for path in CHROME_PATHS if path.is_file()), None)
        if chrome:
            subprocess.Popen([str(chrome), url])
        else:
            os.startfile(url)
    elif sys.platform == "darwin":
        app = ["-a", "Google Chrome"] if Path("/Applications/Google Chrome.app").exists() else []
        subprocess.Popen(["open", *app, url])
    else:
        chrome = shutil.which("google-chrome") or shutil.which("chromium")
        if chrome:
            subprocess.Popen([chrome, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            webbrowser.open(url)


if __name__ == "__main__":
    url = f"http://{config.HOST}:{config.PORT}"
    print(f"SpinSense running at {url}")
    if config.OPEN_BROWSER:
        threading.Timer(1.0, open_in_browser, args=[url]).start()
    create_app().run(host=config.HOST, port=config.PORT, debug=False)