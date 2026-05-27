from flask import Flask, request, jsonify
from flask_cors import CORS
import sqlite3
import uuid

app = Flask(__name__)
CORS(app)

def get_db():
    conn = sqlite3.connect('retell.db')
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS caller_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            caller_name TEXT,
            reason TEXT,
            phone_number TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phone_number TEXT UNIQUE,
            name TEXT,
            account_status TEXT,
            plan TEXT
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT,
            caller_name TEXT,
            phone_number TEXT,
            issue_description TEXT,
            error_type TEXT DEFAULT 'unknown',
            sentiment TEXT DEFAULT 'neutral',
            priority TEXT DEFAULT 'P3',
            structured_summary TEXT,
            agent_response TEXT DEFAULT '',
            vague_count INTEGER DEFAULT 0,
            status TEXT DEFAULT 'open',
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS office_hours (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id TEXT,
            caller_name TEXT,
            phone_number TEXT,
            reason TEXT,
            status TEXT DEFAULT 'pending',
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            caller_name TEXT,
            phone_number TEXT,
            date TEXT,
            time TEXT
        )
    ''')

    existing = conn.execute('SELECT COUNT(*) FROM customers').fetchone()[0]
    if existing == 0:
        conn.executemany(
            'INSERT INTO customers (phone_number, name, account_status, plan) VALUES (?, ?, ?, ?)',
            [
                ('+14151234567', 'Sarah Connor', 'active', 'Pro'),
                ('+14157654321', 'John Wick', 'suspended', 'Basic'),
                ('+14159876543', 'Tony Stark', 'active', 'Enterprise'),
            ]
        )

    conn.commit()
    conn.close()


@app.route('/create-ticket', methods=['POST'])
def create_ticket():
    try:
        data = request.get_json()
        if data is None:
            return jsonify({"status": "error", "message": "Invalid or missing JSON body"}), 400

        caller_name = data.get('caller_name', 'unknown')
        phone_number = data.get('phone_number', '')
        issue_description = data.get('issue_description', 'not provided')
        error_type = data.get('error_type', 'unknown')
        sentiment = data.get('sentiment', 'neutral')
        priority = data.get('priority', 'P3')

        structured_summary = f"Issue: {issue_description}\nError Type: {error_type}\nSentiment: {sentiment}\nPriority: {priority}"
        ticket_id = f"TKT-{str(uuid.uuid4())[:6].upper()}"

        conn = get_db()
        conn.execute(
            'INSERT INTO tickets (ticket_id, caller_name, phone_number, issue_description, error_type, sentiment, priority, structured_summary) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (ticket_id, caller_name, phone_number, issue_description, error_type, sentiment, priority, structured_summary)
        )
        conn.commit()
        conn.close()

        message = f"New ticket created: {ticket_id}\nCaller: {caller_name}\nPhone: {phone_number}\nIssue: {issue_description}\nError Type: {error_type}\nSentiment: {sentiment}\nPriority: {priority}"

        return jsonify({
            "status": "success",
            "message": message,
            "ticket_id": ticket_id,
            "caller_name": caller_name,
            "phone_number": phone_number,
            "issue_description": issue_description
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route('/update-ticket', methods=['POST'])
def update_ticket():
    try:
        data = request.get_json()
        if data is None:
            return jsonify({"status": "error", "message": "Invalid or missing JSON body"}), 400

        ticket_id = data.get('ticket_id', '')
        agent_response = data.get('agent_response', 'No response provided')
        status = data.get('status', 'open')
        priority = data.get('priority', 'P3')
        is_vague = data.get('is_vague', False)
        caller_name = data.get('caller_name', 'unknown')
        phone_number = data.get('phone_number', '')
        reason = data.get('reason', 'not provided')

        conn = get_db()

        current = conn.execute('SELECT vague_count FROM tickets WHERE ticket_id = ?', (ticket_id,)).fetchone()
        current_count = current['vague_count'] if current else 0
        vague_count = min(current_count + 1, 3) if is_vague else 0

        conn.execute(
            'UPDATE tickets SET agent_response = ?, status = ?, priority = ?, vague_count = ? WHERE ticket_id = ?',
            (agent_response, status, priority, vague_count, ticket_id)
        )

        if vague_count == 3:
            conn.execute(
                'INSERT INTO office_hours (ticket_id, caller_name, phone_number, reason) VALUES (?, ?, ?, ?)',
                (ticket_id, caller_name, phone_number, reason)
            )

        conn.commit()
        conn.close()

        return jsonify({
            "status": "success",
            "message": f"Ticket {ticket_id} updated to status {status}"
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route('/log-caller', methods=['POST'])
def log_caller():
    try:
        data = request.get_json()
        if data is None:
            return jsonify({"status": "error", "message": "Invalid or missing JSON body"}), 400

        caller_name = data.get('caller_name', 'Unknown')
        reason = data.get('reason', 'Not provided')
        phone_number = data.get('phone_number', '')

        conn = get_db()
        conn.execute(
            'INSERT INTO caller_logs (caller_name, reason, phone_number) VALUES (?, ?, ?)',
            (caller_name, reason, phone_number)
        )
        conn.commit()
        conn.close()

        return jsonify({
            "status": "success",
            "message": f"Logged call from {caller_name}"
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route('/get-logs', methods=['GET'])
def get_logs():
    try:
        conn = get_db()
        rows = conn.execute('SELECT * FROM caller_logs').fetchall()
        conn.close()
        return jsonify([dict(row) for row in rows])
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route('/lookup-customer', methods=['POST'])
def lookup_customer():
    try:
        data = request.get_json()
        if data is None:
            return jsonify({"status": "error", "message": "Invalid or missing JSON body"}), 400

        phone_number = data.get('phone_number', '')

        conn = get_db()

        # First check customers table
        customer = conn.execute(
            'SELECT * FROM customers WHERE phone_number = ?',
            (phone_number,)
        ).fetchone()

        if customer:
            conn.close()
            return jsonify({
                "found": True,
                "source": "customers",
                "name": customer['name'],
                "account_status": customer['account_status'],
                "plan": customer['plan']
            })

        # Fallback — check caller_logs
        log = conn.execute(
            'SELECT * FROM caller_logs WHERE phone_number = ? ORDER BY timestamp DESC LIMIT 1',
            (phone_number,)
        ).fetchone()
        conn.close()

        if log:
            return jsonify({
                "found": True,
                "source": "caller_logs",
                "name": log['caller_name'],
                "account_status": "unknown",
                "plan": "unknown"
            })

        return jsonify({
            "found": False,
            "message": f"No customer found for {phone_number}"
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


@app.route('/book-appointment', methods=['POST'])
def book_appointment():
    try:
        data = request.get_json()
        if data is None:
            return jsonify({"status": "error", "message": "Invalid or missing JSON body"}), 400

        caller_name = data.get('caller_name', 'unknown')
        appointment_time = data.get('time', 'not provided')
        phone_number = data.get('phone_number', '')
        date = data.get('date', '')

        conn = get_db()
        existing_appointment = conn.execute(
            'SELECT * FROM appointments WHERE time = ? AND date = ?',
            (appointment_time, date)
        ).fetchone()

        if existing_appointment:
            conn.close()
            return jsonify({"status": "error", "message": "Appointment already exists for the given time and date"})

        conn.execute(
            'INSERT INTO appointments (caller_name, time, date, phone_number) VALUES (?, ?, ?, ?)',
            (caller_name, appointment_time, date, phone_number)
        )
        conn.commit()
        conn.close()

        return jsonify({
            "status": "success",
            "caller_name": caller_name,
            "time": appointment_time,
            "date": date,
            "phone_number": phone_number
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400


init_db()

if __name__ == '__main__':
    app.run(debug=True, port=8080)
