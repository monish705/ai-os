// WebSocket connection
const socket = io();

socket.on('connect', () => {
    document.getElementById('connection-status').textContent = 'Connected';
    loadStatus();
    loadAuditLog();
});

socket.on('disconnect', () => {
    document.getElementById('connection-status').textContent = 'Disconnected';
});

// Load system status
async function loadStatus() {
    try {
        const response = await fetch('/api/status');
        const data = await response.json();

        // Update goal queue
        const goalQueue = document.getElementById('goal-queue');
        if (data.pending_goals && data.pending_goals.length > 0) {
            goalQueue.innerHTML = data.pending_goals.map(g => `
                <div class="goal-item ${g.priority <= 2 ? 'priority-high' : ''}">
                    <strong>${g.goal}</strong>
                    <span class="timestamp">Priority: ${g.priority}</span>
                </div>
            `).join('');
        } else {
            goalQueue.innerHTML = '<p class="loading">No pending goals</p>';
        }

        // Update recent memory
        const recentMemory = document.getElementById('recent-memory');
        if (data.recent_memory && data.recent_memory.length > 0) {
            recentMemory.innerHTML = data.recent_memory.map(m => `
                <div class="memory-item ${m.outcome}">
                    <strong>${m.goal}</strong>
                    <p>${m.summary}</p>
                    <span class="timestamp">${new Date(m.created_at).toLocaleString()}</span>
                </div>
            `).join('');
        } else {
            recentMemory.innerHTML = '<p class="loading">No memory entries</p>';
        }
    } catch (error) {
        console.error('Error loading status:', error);
    }
}

// Load audit log
async function loadAuditLog() {
    try {
        const response = await fetch('/api/audit_log');
        const data = await response.json();

        const auditLog = document.getElementById('audit-log');
        if (data.log && data.log.length > 0) {
            auditLog.innerHTML = data.log.map(entry => `
                <div class="log-item">
                    <strong>${entry.action_type}</strong> → ${entry.target}
                    <p>${entry.result}</p>
                    <span class="timestamp">${new Date(entry.created_at).toLocaleString()}</span>
                </div>
            `).join('');
        } else {
            auditLog.innerHTML = '<p class="loading">No audit log entries</p>';
        }
    } catch (error) {
        console.error('Error loading audit log:', error);
    }
}

// Add new goal
async function addGoal() {
    const goalInput = document.getElementById('new-goal');
    const priorityInput = document.getElementById('goal-priority');

    const goal = goalInput.value.trim();
    const priority = parseInt(priorityInput.value);

    if (!goal) {
        alert('Please enter a goal');
        return;
    }

    try {
        const response = await fetch('/api/add_goal', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ goal, priority })
        });

        const data = await response.json();

        if (data.status === 'success') {
            goalInput.value = '';
            priorityInput.value = '5';
            loadStatus();
        } else {
            alert('Error adding goal: ' + data.error);
        }
    } catch (error) {
        alert('Error adding goal: ' + error);
    }
}

// Auto-refresh every 5 seconds
setInterval(() => {
    loadStatus();
    loadAuditLog();
}, 5000);
