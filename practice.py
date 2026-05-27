from Flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3

@app.route('/test', methods=['POST'])
def test():
    data = request.get_json()
    name = data.get('name', 'unknown')
    reason = data.get('reason', 'not provided')

    conn = get_db()
    conn.execute(
        `INSERT INTO caller_logs (caller_name, reason) VALUES (?, ?)`, (name, reason))
    conn.commit()
    conn.close()

    return jsonify({"status": "success", "name": name, "reason": reason})