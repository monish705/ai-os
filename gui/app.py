"""GUI Monitoring Interface - Web dashboard for AI-OS"""
from flask import Flask, render_template, jsonify, request
from flask_socketio import SocketIO, emit
import psycopg2
import json
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = 'ai-os-secret-key'
socketio = SocketIO(app, cors_allowed_origins="*")

# Database connection
def get_db():
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME", "ai_memory"),
        user=os.getenv("DB_USER", "ai_agent"),
        password=os.getenv("DB_PASSWORD", "changeme"),
        host=os.getenv("DB_HOST", "memory-store")
    )


@app.route('/')
def index():
    """Main dashboard"""
    return render_template('dashboard.html')


@app.route('/api/status')
def get_status():
    """Get current system status"""
    try:
        # Read current goals
        goals_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "workspace",
            "goals.json"
        )
        
        with open(goals_file, 'r') as f:
            goals = json.load(f)
        
        # Get recent memory
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT goal, summary, outcome, created_at
                FROM episodic_memory
                ORDER BY created_at DESC
                LIMIT 10
            """)
            recent_memory = [
                {
                    "goal": r[0],
                    "summary": r[1],
                    "outcome": r[2],
                    "created_at": str(r[3])
                }
                for r in cur.fetchall()
            ]
        
        conn.close()
        
        return jsonify({
            "pending_goals": goals.get("pending", []),
            "completed_goals": goals.get("completed", []),
            "recent_memory": recent_memory
        })
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/audit_log')
def get_audit_log():
    """Get recent audit log entries"""
    try:
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("""
                SELECT action_type, target, params, result, created_at
                FROM audit_log
                ORDER BY created_at DESC
                LIMIT 50
            """)
            
            log_entries = [
                {
                    "action_type": r[0],
                    "target": r[1],
                    "params": r[2],
                    "result": r[3],
                    "created_at": str(r[4])
                }
                for r in cur.fetchall()
            ]
        
        conn.close()
        
        return jsonify({"log": log_entries})
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/add_goal', methods=['POST'])
def add_goal():
    """Add a new goal"""
    try:
        data = request.json
        goal = data.get('goal')
        priority = data.get('priority', 5)
        
        # Read current goals
        goals_file = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "workspace",
            "goals.json"
        )
        
        with open(goals_file, 'r') as f:
            goals = json.load(f)
        
        # Add new goal
        goals["pending"].append({
            "goal": goal,
            "priority": priority
        })
        
        # Write back
        with open(goals_file, 'w') as f:
            json.dump(goals, f, indent=2)
        
        return jsonify({"status": "success", "goal": goal})
    
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    emit('status', {'message': 'Connected to AI-OS monitoring'})


if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
