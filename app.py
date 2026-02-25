import os
import json
from flask import Flask, request, jsonify
import subprocess
import threading

app = Flask(__name__)

# Configuration - should be set via environment variables in Docker
# The script will use the existing run_pipeline.py logic
PIPELINE_PATH = "/app/run_pipeline.py"
PYTHON_BIN = "python3"
COOKIES_PATH = "/app/cookies.txt"

@app.route('/process-reel', methods=['POST'])
def process_reel():
    data = request.json
    if not data or 'url' not in data:
        return jsonify({"error": "Missing URL"}), 400
    
    reel_url = data['url']
    
    # We run the pipeline in a background thread so the phone doesn't wait
    # Or we can run it synchronously if you want the confirmation immediately
    def run_sync():
        try:
            cmd = [
                PYTHON_BIN, 
                PIPELINE_PATH, 
                reel_url, 
                "--sessionid", COOKIES_PATH
            ]
            result = subprocess.run(cmd, capture_output=True, text=True)
            print(f"Pipeline output for {reel_url}:\n{result.stdout}")
            if result.stderr:
                print(f"Pipeline error:\n{result.stderr}")
        except Exception as e:
            print(f"Failed to run pipeline: {e}")

    thread = threading.Thread(target=run_sync)
    thread.start()

    return jsonify({
        "status": "accepted",
        "message": "Processing started in background",
        "url": reel_url
    }), 202

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"}), 200

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(host='0.0.0.0', port=port)
