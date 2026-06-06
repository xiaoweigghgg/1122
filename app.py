"""Hospital escort service - Flask backend"""
import hashlib
import os
import uuid
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, request, jsonify, session, send_from_directory, g
from database import get_db, init_db

app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = 'peizhen_fuwu_2024_secret_key_fixed'
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=24)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'code': 401, 'msg': 'Please login'}), 401
        g.user_id = session['user_id']
        g.user_role = session.get('role', 'customer')
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'code': 401, 'msg': 'Please login'}), 401
        if session.get('role') != 'admin':
            return jsonify({'code': 403, 'msg': 'No permission'}), 403
        g.user_id = session['user_id']
        g.user_role = 'admin'
        return f(*args, **kwargs)
    return decorated


def hash_pwd(pwd):
    return hashlib.sha256(pwd.encode()).hexdigest()


def generate_order_no():
    return datetime.now().strftime('%Y%m%d%H%M%S') + str(uuid.uuid4().hex)[:6].upper()


# Page routes
@app.route('/')
def index():
    return send_from_directory('templates', 'index.html')


@app.route('/admin')
def admin():
    return send_from_directory('templates', 'admin.html')


# Auth
@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    real_name = data.get('real_name', '').strip()
    phone = data.get('phone', '').strip()
    if not username or not password:
        return jsonify({'code': 400, 'msg': 'Username and password required'})
    db = get_db()
    existing = db.execute("SELECT id FROM users WHERE username = ?", (username,)).fetchone()
    if existing:
        db.close()
        return jsonify({'code': 400, 'msg': 'Username exists'})
    db.execute(
        "INSERT INTO users (username, password, real_name, phone, role) VALUES (?, ?, ?, ?, ?)",
        (username, hash_pwd(password), real_name, phone, 'customer')
    )
    db.commit()
    db.close()
    return jsonify({'code': 200, 'msg': 'OK'})


@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    if not username or not password:
        return jsonify({'code': 400, 'msg': 'Username and password required'})
    db = get_db()
    user = db.execute(
        "SELECT id, username, real_name, phone, role, password FROM users WHERE username = ?",
        (username,)
    ).fetchone()
    db.close()
    if not user or user['password'] != hash_pwd(password):
        return jsonify({'code': 400, 'msg': 'Invalid credentials'})
    session.clear()
    session['user_id'] = user['id']
    session['username'] = user['username']
    session['real_name'] = user['real_name']
    session['role'] = user['role']
    session.permanent = True
    return jsonify({
        'code': 200,
        'msg': 'Login OK',
        'data': {
            'id': user['id'],
            'username': user['username'],
            'real_name': user['real_name'],
            'phone': user['phone'],
            'role': user['role']
        }
    })


@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'code': 200, 'msg': 'Logged out'})


@app.route('/api/user/me')
def user_me():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': 'Not logged in'})
    db = get_db()
    user = db.execute(
        "SELECT id, username, real_name, phone, role, avatar, gender, age FROM users WHERE id = ?",
        (session['user_id'],)
    ).fetchone()
    db.close()
    if not user:
        return jsonify({'code': 404, 'msg': 'User not found'})
    return jsonify({'code': 200, 'data': dict(user)})


@app.route('/api/user/profile', methods=['PUT'])
@login_required
def update_profile():
    data = request.json
    db = get_db()
    db.execute(
        "UPDATE users SET real_name=?, phone=?, gender=?, age=? WHERE id=?",
        (data.get('real_name', ''), data.get('phone', ''), data.get('gender', ''),
         data.get('age'), g.user_id)
    )
    db.commit()
    db.close()
    return jsonify({'code': 200, 'msg': 'Updated'})


# Services
@app.route('/api/services')
def get_services():
    db = get_db()
    services = db.execute(
        "SELECT * FROM services WHERE status='active' ORDER BY sort_order, id"
    ).fetchall()
    db.close()
    return jsonify({'code': 200, 'data': [dict(s) for s in services]})


@app.route('/api/services/<int:sid>')
def get_service(sid):
    db = get_db()
    s = db.execute("SELECT * FROM services WHERE id = ?", (sid,)).fetchone()
    db.close()
    if not s:
        return jsonify({'code': 404, 'msg': 'Service not found'})
    return jsonify({'code': 200, 'data': dict(s)})


# Orders
@app.route('/api/orders', methods=['POST'])
@login_required
def create_order():
    data = request.json
    required = ['service_id', 'patient_name', 'patient_phone', 'hospital', 'appointment_date', 'appointment_time']
    for f in required:
        if not data.get(f):
            return jsonify({'code': 400, 'msg': 'Missing field: {}'.format(f)})

    db = get_db()
    service = db.execute("SELECT * FROM services WHERE id = ? AND status='active'", (data['service_id'],)).fetchone()
    if not service:
        db.close()
        return jsonify({'code': 404, 'msg': 'Service not found'})

    order_no = generate_order_no()
    db.execute('''
        INSERT INTO orders (order_no, user_id, service_id, patient_name, patient_gender, patient_age, patient_phone,
                            hospital, department, appointment_date, appointment_time, amount, status, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
    ''', (
        order_no, g.user_id, data['service_id'], data['patient_name'], data.get('patient_gender', ''),
        data.get('patient_age'), data['patient_phone'], data['hospital'], data.get('department', ''),
        data['appointment_date'], data['appointment_time'], service['price'], data.get('notes', '')
    ))
    db.commit()
    db.close()
    return jsonify({'code': 200, 'msg': 'Order created', 'data': {'order_no': order_no}})


@app.route('/api/orders')
@login_required
def get_orders():
    status_filter = request.args.get('status', '')
    db = get_db()
    query = '''
        SELECT o.*, s.name as service_name, s.icon as service_icon, s.category as service_category
        FROM orders o
        JOIN services s ON o.service_id = s.id
        WHERE o.user_id = ?
    '''
    params = [g.user_id]
    if status_filter and status_filter != 'all':
        query += " AND o.status = ?"
        params.append(status_filter)
    query += " ORDER BY o.created_at DESC"
    orders = db.execute(query, params).fetchall()
    db.close()
    return jsonify({'code': 200, 'data': [dict(o) for o in orders]})


@app.route('/api/orders/<int:oid>/cancel', methods=['PUT'])
@login_required
def cancel_order(oid):
    db = get_db()
    order = db.execute("SELECT * FROM orders WHERE id = ? AND user_id = ?", (oid, g.user_id)).fetchone()
    if not order:
        db.close()
        return jsonify({'code': 404, 'msg': 'Order not found'})
    if order['status'] not in ('pending',):
        db.close()
        return jsonify({'code': 400, 'msg': 'Cannot cancel'})
    db.execute("UPDATE orders SET status='cancelled' WHERE id = ?", (oid,))
    db.commit()
    db.close()
    return jsonify({'code': 200, 'msg': 'Cancelled'})


# Medical records
@app.route('/api/medical-records')
@login_required
def get_medical_records():
    db = get_db()
    records = db.execute(
        "SELECT * FROM medical_records WHERE user_id = ? ORDER BY record_date DESC",
        (g.user_id,)
    ).fetchall()
    db.close()
    return jsonify({'code': 200, 'data': [dict(r) for r in records]})


@app.route('/api/medical-records', methods=['POST'])
@login_required
def create_medical_record():
    data = request.json
    if not data.get('diagnosis') or not data.get('hospital'):
        return jsonify({'code': 400, 'msg': 'Diagnosis and hospital required'})
    db = get_db()
    db.execute('''
        INSERT INTO medical_records (user_id, diagnosis, hospital, department, doctor, record_date, prescription, notes)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        g.user_id, data['diagnosis'], data['hospital'], data.get('department', ''),
        data.get('doctor', ''), data.get('record_date', datetime.now().strftime('%Y-%m-%d')),
        data.get('prescription', ''), data.get('notes', '')
    ))
    db.commit()
    db.close()
    return jsonify({'code': 200, 'msg': 'Record added'})


# Admin
@app.route('/api/admin/stats')
@admin_required
def admin_stats():
    db = get_db()
    today = datetime.now().strftime('%Y-%m-%d')
    total_users = db.execute("SELECT COUNT(*) FROM users WHERE role='customer'").fetchone()[0]
    total_orders = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    today_orders = db.execute("SELECT COUNT(*) FROM orders WHERE appointment_date = ?", (today,)).fetchone()[0]
    pending_orders = db.execute("SELECT COUNT(*) FROM orders WHERE status='pending'").fetchone()[0]
    revenue = db.execute("SELECT COALESCE(SUM(amount), 0) FROM orders WHERE status NOT IN ('cancelled', 'refunded')").fetchone()[0]
    today_revenue = db.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM orders WHERE appointment_date = ? AND status NOT IN ('cancelled', 'refunded')",
        (today,)
    ).fetchone()[0]
    db.close()
    return jsonify({
        'code': 200,
        'data': {
            'total_users': total_users,
            'total_orders': total_orders,
            'today_orders': today_orders,
            'pending_orders': pending_orders,
            'revenue': revenue,
            'today_revenue': today_revenue
        }
    })


@app.route('/api/admin/orders')
@admin_required
def admin_orders():
    status_filter = request.args.get('status', '')
    search = request.args.get('search', '')
    db = get_db()
    query = '''
        SELECT o.*, s.name as service_name, s.icon as service_icon,
               u.real_name as user_name, u.phone as user_phone
        FROM orders o
        JOIN services s ON o.service_id = s.id
        JOIN users u ON o.user_id = u.id
        WHERE 1=1
    '''
    params = []
    if status_filter and status_filter != 'all':
        query += " AND o.status = ?"
        params.append(status_filter)
    if search:
        query += " AND (o.order_no LIKE ? OR u.real_name LIKE ? OR u.phone LIKE ? OR o.patient_name LIKE ?)"
        like = '%{}%'.format(search)
        params.extend([like, like, like, like])
    query += " ORDER BY o.created_at DESC"
    orders = db.execute(query, params).fetchall()
    db.close()
    return jsonify({'code': 200, 'data': [dict(o) for o in orders]})


@app.route('/api/admin/orders/<int:oid>/status', methods=['PUT'])
@admin_required
def update_order_status(oid):
    data = request.json
    new_status = data.get('status')
    valid_statuses = ['confirmed', 'in_progress', 'completed', 'cancelled']
    if new_status not in valid_statuses:
        return jsonify({'code': 400, 'msg': 'Invalid status'})
    db = get_db()
    db.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, oid))
    db.commit()
    db.close()
    return jsonify({'code': 200, 'msg': 'Status updated'})


@app.route('/api/admin/services', methods=['GET'])
@admin_required
def admin_get_services():
    db = get_db()
    services = db.execute("SELECT * FROM services ORDER BY sort_order, id").fetchall()
    db.close()
    return jsonify({'code': 200, 'data': [dict(s) for s in services]})


@app.route('/api/admin/services', methods=['POST'])
@admin_required
def admin_add_service():
    data = request.json
    if not data.get('name') or not data.get('price'):
        return jsonify({'code': 400, 'msg': 'Name and price required'})
    db = get_db()
    db.execute('''
        INSERT INTO services (name, description, price, unit, duration, icon, category, status, sort_order)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        data['name'], data.get('description', ''), data['price'],
        data.get('unit', 'ci'), data.get('duration', ''),
        data.get('icon', '📋'), data.get('category', ''),
        data.get('status', 'active'), data.get('sort_order', 0)
    ))
    db.commit()
    db.close()
    return jsonify({'code': 200, 'msg': 'Service added'})


@app.route('/api/admin/services/<int:sid>', methods=['PUT'])
@admin_required
def admin_update_service(sid):
    data = request.json
    db = get_db()
    db.execute('''
        UPDATE services SET name=?, description=?, price=?, unit=?, duration=?, icon=?, category=?, status=?, sort_order=?
        WHERE id=?
    ''', (
        data.get('name'), data.get('description'), data.get('price'),
        data.get('unit', 'ci'), data.get('duration', ''),
        data.get('icon', '📋'), data.get('category', ''),
        data.get('status', 'active'), data.get('sort_order', 0), sid
    ))
    db.commit()
    db.close()
    return jsonify({'code': 200, 'msg': 'Service updated'})


@app.route('/api/admin/services/<int:sid>', methods=['DELETE'])
@admin_required
def admin_delete_service(sid):
    db = get_db()
    count = db.execute("SELECT COUNT(*) FROM orders WHERE service_id = ?", (sid,)).fetchone()[0]
    if count > 0:
        db.execute("UPDATE services SET status='inactive' WHERE id = ?", (sid,))
    else:
        db.execute("DELETE FROM services WHERE id = ?", (sid,))
    db.commit()
    db.close()
    return jsonify({'code': 200, 'msg': 'Service deleted'})


@app.route('/api/admin/users')
@admin_required
def admin_users():
    db = get_db()
    users = db.execute("SELECT id, username, real_name, phone, role, gender, age, created_at FROM users ORDER BY created_at DESC").fetchall()
    db.close()
    return jsonify({'code': 200, 'data': [dict(u) for u in users]})


if __name__ == '__main__':
    init_db()
    print("=" * 50)
    print("Hospital Escort Service System")
    print("Frontend: http://localhost:5000")
    print("Admin:    http://localhost:5000/admin")
    print("Admin account: admin / admin123")
    print("Test account:  test / 123456")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
