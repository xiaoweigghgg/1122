"""数据库模型和初始化"""
import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data.db')


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            real_name TEXT,
            phone TEXT,
            role TEXT DEFAULT 'customer',
            avatar TEXT DEFAULT 'default',
            gender TEXT,
            age INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT,
            price REAL NOT NULL,
            unit TEXT DEFAULT '次',
            duration TEXT,
            icon TEXT,
            category TEXT,
            status TEXT DEFAULT 'active',
            sort_order INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_no TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL,
            service_id INTEGER NOT NULL,
            patient_name TEXT NOT NULL,
            patient_gender TEXT,
            patient_age INTEGER,
            patient_phone TEXT NOT NULL,
            hospital TEXT NOT NULL,
            department TEXT,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT DEFAULT 'pending',
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (service_id) REFERENCES services(id)
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS medical_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            diagnosis TEXT,
            hospital TEXT,
            department TEXT,
            doctor TEXT,
            record_date TEXT,
            prescription TEXT,
            report_url TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            direction TEXT DEFAULT 'incoming',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    # 插入默认管理员和测试数据
    import hashlib
    admin_pwd = hashlib.sha256('admin123'.encode()).hexdigest()
    cur.execute(
        "INSERT OR IGNORE INTO users (username, password, real_name, phone, role) VALUES (?, ?, ?, ?, ?)",
        ('admin', admin_pwd, '系统管理员', '13800000000', 'admin')
    )
    customer_pwd = hashlib.sha256('123456'.encode()).hexdigest()
    cur.execute(
        "INSERT OR IGNORE INTO users (username, password, real_name, phone, role) VALUES (?, ?, ?, ?, ?)",
        ('test', customer_pwd, '张三', '13900000001', 'customer')
    )

    # 插入默认服务项目 (name is UNIQUE so duplicates are ignored)
    services = [
        ('门诊陪诊', '全程陪同门诊就医，包括挂号、缴费、取药、检查引导等，让就医更省心', 299, '次', '约4小时', '🏥', '门诊陪护'),
        ('住院陪护', '24小时住院陪护服务，照顾患者日常生活起居，协助与医护人员沟通', 498, '天', '24小时', '🛏️', '住院陪护'),
        ('检查陪同', '陪同患者完成各类检查项目，帮助患者了解检查流程和注意事项', 199, '次', '约2小时', '🔬', '检查陪同'),
        ('取药送药', '代取药、代送药服务，根据处方在医院药房取药并送达指定地点', 99, '次', '约1小时', '💊', '送药服务'),
        ('代问诊', '代为前往医院问诊，根据患者病情描述与医生沟通，获取诊疗建议', 259, '次', '约3小时', '📋', '代问诊'),
        ('出入院办理', '协助办理入院、出院手续，整理病历资料，对接医护沟通', 349, '次', '约3小时', '📝', '出入院'),
        ('陪检VIP套餐', '专属一对一陪护，包含全程门诊+所有检查陪同+取药送药，享优先通道', 888, '天', '全天', '⭐', 'VIP套餐'),
        ('夜间急诊陪诊', '夜间突发急诊陪护，快速响应，协助挂号、缴费、取药、检查', 399, '次', '约3小时', '🌙', '急诊陪护'),
    ]

    for s in services:
        cur.execute(
            "INSERT OR IGNORE INTO services (name, description, price, unit, duration, icon, category) VALUES (?, ?, ?, ?, ?, ?, ?)",
            s
        )

    conn.commit()
    conn.close()
    print("数据库初始化完成")
