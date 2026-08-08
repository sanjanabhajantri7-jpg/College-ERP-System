import os
import logging
from datetime import datetime, date, time
from werkzeug.security import generate_password_hash
import mysql.connector
from mysql.connector import pooling, Error
import sqlite3
from config import Config

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

_pool = None
USE_SQLITE = False
SQLITE_DB_FILE = 'college_erp.db'

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    role TEXT CHECK(role IN ('admin', 'faculty', 'student')) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    code TEXT NOT NULL UNIQUE,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    department_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    code TEXT NOT NULL UNIQUE,
    credits INTEGER NOT NULL DEFAULT 3,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    roll_number TEXT NOT NULL UNIQUE,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    gender TEXT,
    dob DATE,
    phone TEXT,
    address TEXT,
    photo_path TEXT DEFAULT NULL,
    department_id INTEGER NOT NULL,
    admission_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS faculty (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    employee_id TEXT NOT NULL UNIQUE,
    first_name TEXT NOT NULL,
    last_name TEXT NOT NULL,
    gender TEXT,
    dob DATE,
    phone TEXT,
    address TEXT,
    designation TEXT,
    department_id INTEGER NOT NULL,
    hire_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (department_id) REFERENCES departments(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    date DATE NOT NULL,
    status TEXT CHECK(status IN ('present', 'absent', 'late')) NOT NULL DEFAULT 'present',
    marked_by INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    FOREIGN KEY (marked_by) REFERENCES faculty(id) ON DELETE CASCADE,
    UNIQUE (student_id, course_id, date)
);

CREATE TABLE IF NOT EXISTS marks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    exam_type TEXT NOT NULL,
    marks_obtained REAL NOT NULL,
    max_marks REAL NOT NULL,
    grade TEXT DEFAULT NULL,
    uploaded_by INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    FOREIGN KEY (uploaded_by) REFERENCES faculty(id) ON DELETE CASCADE,
    UNIQUE (student_id, course_id, exam_type)
);

CREATE TABLE IF NOT EXISTS fees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    amount_total REAL NOT NULL,
    amount_paid REAL NOT NULL DEFAULT 0.00,
    due_date DATE NOT NULL,
    status TEXT CHECK(status IN ('paid', 'partial', 'unpaid')) NOT NULL DEFAULT 'unpaid',
    payment_date TIMESTAMP NULL DEFAULT NULL,
    receipt_number TEXT DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS timetable (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL,
    faculty_id INTEGER NOT NULL,
    day_of_week TEXT CHECK(day_of_week IN ('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday')) NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    classroom TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    FOREIGN KEY (faculty_id) REFERENCES faculty(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    target_role TEXT CHECK(target_role IN ('all', 'admin', 'faculty', 'student')) NOT NULL DEFAULT 'all',
    created_by INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE CASCADE
);
"""

def get_sqlite_conn():
    # Register custom adapters/converters to parse date/datetime/time correctly
    import sqlite3
    from datetime import datetime, date, time
    
    try:
        sqlite3.register_adapter(date, lambda d: d.isoformat())
        sqlite3.register_adapter(datetime, lambda dt: dt.isoformat())
        sqlite3.register_adapter(time, lambda t: t.isoformat())
    except Exception:
        pass

    try:
        sqlite3.register_converter('date', lambda s: date.fromisoformat(s.decode('utf-8')) if s else None)
        sqlite3.register_converter('timestamp', lambda s: datetime.fromisoformat(s.decode('utf-8').replace(' ', 'T')) if s else None)
        sqlite3.register_converter('time', lambda s: time.fromisoformat(s.decode('utf-8')) if s else None)
    except Exception:
        pass
        
    conn = sqlite3.connect(SQLITE_DB_FILE, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn


def get_pool():
    global _pool, USE_SQLITE
    if USE_SQLITE:
        return None
    if _pool is None:
        try:
            # 1. Establish connection without database first to ensure database exists
            conn = mysql.connector.connect(
                host=Config.MYSQL_HOST,
                user=Config.MYSQL_USER,
                password=Config.MYSQL_PASSWORD,
                port=Config.MYSQL_PORT,
                connect_timeout=3
            )
            cursor = conn.cursor()
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {Config.MYSQL_DB}")
            conn.commit()
            cursor.close()
            conn.close()
            logger.info(f"Database '{Config.MYSQL_DB}' verified/created.")

            # 2. Initialize connection pool
            _pool = pooling.MySQLConnectionPool(
                pool_name="erp_pool",
                pool_size=10,
                pool_reset_mode='session',
                host=Config.MYSQL_HOST,
                user=Config.MYSQL_USER,
                password=Config.MYSQL_PASSWORD,
                database=Config.MYSQL_DB,
                port=Config.MYSQL_PORT
            )
            logger.info("MySQL Connection Pool initialized successfully.")
        except Exception as e:
            logger.warning(f"Error initializing MySQL connection: {e}")
            logger.warning("Falling back to local SQLite database (college_erp.db)...")
            USE_SQLITE = True
    return _pool

def get_db_connection():
    global USE_SQLITE
    if USE_SQLITE:
        return None
    try:
        pool = get_pool()
        if USE_SQLITE:
            return None
        return pool.get_connection()
    except Error as e:
        logger.warning(f"Failed to get MySQL connection: {e}. Attempting SQLite fallback.")
        USE_SQLITE = True
        return None

def query_db(query, args=(), one=False):
    """Execute a query and retrieve results. Returns dictionary format for clean front-end consumption."""
    global USE_SQLITE
    if USE_SQLITE:
        conn = None
        try:
            conn = get_sqlite_conn()
            cursor = conn.cursor()
            q = query.replace('%s', '?')
            cursor.execute(q, args)
            rv = [dict(row) for row in cursor.fetchall()]
            cursor.close()
            conn.close()
            return (rv[0] if rv else None) if one else rv
        except sqlite3.Error as e:
            logger.error(f"SQLite Query Error: {e}\nQuery: {query}\nArgs: {args}")
            if conn:
                conn.close()
            raise e

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        if USE_SQLITE:
            return query_db(query, args, one)
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, args)
        rv = cursor.fetchall()
        cursor.close()
        conn.close()
        return (rv[0] if rv else None) if one else rv
    except Exception as e:
        logger.error(f"Database Query Error: {e}\nQuery: {query}\nArgs: {args}")
        if cursor:
            cursor.close()
        if conn:
            conn.close()
        if not USE_SQLITE:
            logger.warning("MySQL query failed. Switching to SQLite fallback.")
            USE_SQLITE = True
            return query_db(query, args, one)
        raise e

def execute_db(query, args=(), commit=True):
    """Execute a insert/update/delete operation. Returns the last inserted ID or number of affected rows."""
    global USE_SQLITE
    if USE_SQLITE:
        conn = None
        try:
            conn = get_sqlite_conn()
            cursor = conn.cursor()
            q = query.replace('%s', '?')
            cursor.execute(q, args)
            if commit:
                conn.commit()
            last_id = cursor.lastrowid
            rowcount = cursor.rowcount
            cursor.close()
            conn.close()
            return last_id if last_id else rowcount
        except sqlite3.Error as e:
            logger.error(f"SQLite Execution Error: {e}\nQuery: {query}\nArgs: {args}")
            if conn and commit:
                conn.rollback()
            if conn:
                conn.close()
            raise e

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        if USE_SQLITE:
            return execute_db(query, args, commit)
        cursor = conn.cursor()
        cursor.execute(query, args)
        if commit:
            conn.commit()
        last_id = cursor.lastrowid
        rowcount = cursor.rowcount
        cursor.close()
        conn.close()
        return last_id if last_id else rowcount
    except Exception as e:
        logger.error(f"Database Execution Error: {e}\nQuery: {query}\nArgs: {args}")
        if conn and commit:
            conn.rollback()
        if cursor:
            cursor.close()
        if conn:
            conn.close()
        if not USE_SQLITE:
            logger.warning("MySQL execution failed. Switching to SQLite fallback.")
            USE_SQLITE = True
            return execute_db(query, args, commit)
        raise e


def init_db(schema_file_path, force=False):
    """Initializes schema and runs seed operations if DB is uninitialized or force is True."""
    if not os.path.exists(schema_file_path):
        logger.error(f"Schema file not found: {schema_file_path}")
        return False
        
    try:
        get_pool()  # Initialize connection pool or fallback to SQLite
        if not force:
            # Check if users table already exists to avoid wiping existing database
            try:
                if USE_SQLITE:
                    tables = query_db("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
                else:
                    tables = query_db("SHOW TABLES LIKE 'users'")
                if tables:
                    logger.info("Database tables already exist. Skipping schema installation.")
                    return True
            except Exception:
                pass # Proceed to install schema
                
        if USE_SQLITE:
            logger.info("Initializing SQLite database schema...")
            conn = get_sqlite_conn()
            cursor = conn.cursor()
            cursor.executescript(SQLITE_SCHEMA)
            conn.commit()
            cursor.close()
            conn.close()
            logger.info("SQLite database schema applied successfully.")
            seed_db()
            return True

        logger.info("Initializing MySQL database schema...")
        
        with open(schema_file_path, 'r', encoding='utf-8') as f:
            schema_sql = f.read()

        # Connect directly to execute multi-statement SQL script
        conn = mysql.connector.connect(
            host=Config.MYSQL_HOST,
            user=Config.MYSQL_USER,
            password=Config.MYSQL_PASSWORD,
            port=Config.MYSQL_PORT
        )
        cursor = conn.cursor()
        
        # Execute each statement
        for result in cursor.execute(schema_sql, multi=True):
            pass  # Force evaluation of statement generator
            
        conn.commit()
        cursor.close()
        conn.close()
        logger.info("Database schema applied successfully.")
        
        # Seed initial data
        seed_db()
        return True
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        return False

def seed_db():
    """Seeds the database with standard departments, courses, users, faculty, students, grades, fees, schedule."""
    logger.info("Seeding database with sample ERP records...")
    
    # 1. Check if seeded data already exists
    admin_check = query_db("SELECT id FROM users WHERE username = 'admin'", one=True)
    if admin_check:
        logger.info("Database already seeded. Skipping.")
        return

    try:
        # A. Seed Users
        # Admin
        admin_pw = generate_password_hash("admin123")
        admin_id = execute_db(
            "INSERT INTO users (username, password_hash, email, role) VALUES (%s, %s, %s, 'admin')",
            ("admin", admin_pw, "admin@college.edu")
        )
        
        # Faculty 1 (Computer Science)
        fac1_pw = generate_password_hash("faculty123")
        fac1_user_id = execute_db(
            "INSERT INTO users (username, password_hash, email, role) VALUES (%s, %s, %s, 'faculty')",
            ("faculty1", fac1_pw, "faculty1@college.edu")
        )
        
        # Faculty 2 (Mechanical Engineering)
        fac2_pw = generate_password_hash("faculty222")
        fac2_user_id = execute_db(
            "INSERT INTO users (username, password_hash, email, role) VALUES (%s, %s, %s, 'faculty')",
            ("faculty2", fac2_pw, "faculty2@college.edu")
        )
        
        # Student 1 (Computer Science)
        stu1_pw = generate_password_hash("student123")
        stu1_user_id = execute_db(
            "INSERT INTO users (username, password_hash, email, role) VALUES (%s, %s, %s, 'student')",
            ("student1", stu1_pw, "student1@college.edu")
        )
        
        # Student 2 (Mechanical Engineering)
        stu2_pw = generate_password_hash("student222")
        stu2_user_id = execute_db(
            "INSERT INTO users (username, password_hash, email, role) VALUES (%s, %s, %s, 'student')",
            ("student2", stu2_pw, "student2@college.edu")
        )

        # B. Seed Departments
        dept_cs_id = execute_db(
            "INSERT INTO departments (name, code, description) VALUES (%s, %s, %s)",
            ("Computer Science & Engineering", "CSE", "Department of Computer Science and Engineering offering high-tech labs and research.")
        )
        dept_me_id = execute_db(
            "INSERT INTO departments (name, code, description) VALUES (%s, %s, %s)",
            ("Mechanical Engineering", "ME", "Department of Mechanical Engineering, covering thermodynamics, fluid dynamics, and robotics.")
        )

        # C. Seed Courses
        course_dsa_id = execute_db(
            "INSERT INTO courses (department_id, name, code, credits) VALUES (%s, %s, %s, %s)",
            (dept_cs_id, "Data Structures & Algorithms", "CSE-201", 4)
        )
        course_web_id = execute_db(
            "INSERT INTO courses (department_id, name, code, credits) VALUES (%s, %s, %s, %s)",
            (dept_cs_id, "Advanced Web Development", "CSE-302", 3)
        )
        course_thermo_id = execute_db(
            "INSERT INTO courses (department_id, name, code, credits) VALUES (%s, %s, %s, %s)",
            (dept_me_id, "Applied Thermodynamics", "ME-102", 4)
        )

        # D. Seed Faculty
        fac1_id = execute_db(
            "INSERT INTO faculty (user_id, employee_id, first_name, last_name, gender, dob, phone, address, designation, department_id, hire_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (fac1_user_id, "EMP001", "John", "Doe", "Male", date(1982, 4, 15), "1234567890", "123 Academic Block, CSE Lane", "Professor", dept_cs_id, date(2018, 7, 1))
        )
        fac2_id = execute_db(
            "INSERT INTO faculty (user_id, employee_id, first_name, last_name, gender, dob, phone, address, designation, department_id, hire_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (fac2_user_id, "EMP002", "Jane", "Smith", "Female", date(1987, 11, 23), "9876543210", "456 Engineering Wing, ME Ave", "Associate Professor", dept_me_id, date(2021, 1, 10))
        )

        # E. Seed Students
        stu1_id = execute_db(
            "INSERT INTO students (user_id, roll_number, first_name, last_name, gender, dob, phone, address, photo_path, department_id, admission_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (stu1_user_id, "STU001", "Alice", "Green", "Female", date(2004, 3, 14), "5551234567", "789 Campus Dorms, Room A", None, dept_cs_id, date(2023, 8, 1))
        )
        stu2_id = execute_db(
            "INSERT INTO students (user_id, roll_number, first_name, last_name, gender, dob, phone, address, photo_path, department_id, admission_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (stu2_user_id, "STU002", "Bob", "Brown", "Male", date(2003, 9, 28), "5559876543", "789 Campus Dorms, Room B", None, dept_me_id, date(2023, 8, 1))
        )

        # F. Seed Timetable
        # CS Timetable
        execute_db(
            "INSERT INTO timetable (course_id, faculty_id, day_of_week, start_time, end_time, classroom) VALUES (%s, %s, 'Monday', %s, %s, %s)",
            (course_dsa_id, fac1_id, time(9, 0), time(10, 30), "Room 301, CS Block")
        )
        execute_db(
            "INSERT INTO timetable (course_id, faculty_id, day_of_week, start_time, end_time, classroom) VALUES (%s, %s, 'Wednesday', %s, %s, %s)",
            (course_dsa_id, fac1_id, time(9, 0), time(10, 30), "Room 301, CS Block")
        )
        execute_db(
            "INSERT INTO timetable (course_id, faculty_id, day_of_week, start_time, end_time, classroom) VALUES (%s, %s, 'Tuesday', %s, %s, %s)",
            (course_web_id, fac1_id, time(11, 0), time(12, 30), "Lab 2, IT Center")
        )
        execute_db(
            "INSERT INTO timetable (course_id, faculty_id, day_of_week, start_time, end_time, classroom) VALUES (%s, %s, 'Thursday', %s, %s, %s)",
            (course_web_id, fac1_id, time(11, 0), time(12, 30), "Lab 2, IT Center")
        )
        # ME Timetable
        execute_db(
            "INSERT INTO timetable (course_id, faculty_id, day_of_week, start_time, end_time, classroom) VALUES (%s, %s, 'Monday', %s, %s, %s)",
            (course_thermo_id, fac2_id, time(13, 0), time(14, 30), "Room 105, Mech Annex")
        )
        execute_db(
            "INSERT INTO timetable (course_id, faculty_id, day_of_week, start_time, end_time, classroom) VALUES (%s, %s, 'Friday', %s, %s, %s)",
            (course_thermo_id, fac2_id, time(13, 0), time(14, 30), "Room 105, Mech Annex")
        )

        # G. Seed Attendance
        # Seed attendance for DSA course (Student 1) - Present twice, absent once
        execute_db(
            "INSERT INTO attendance (student_id, course_id, date, status, marked_by) VALUES (%s, %s, %s, 'present', %s)",
            (stu1_id, course_dsa_id, date(2026, 7, 20), fac1_id)
        )
        execute_db(
            "INSERT INTO attendance (student_id, course_id, date, status, marked_by) VALUES (%s, %s, %s, 'present', %s)",
            (stu1_id, course_dsa_id, date(2026, 7, 22), fac1_id)
        )
        execute_db(
            "INSERT INTO attendance (student_id, course_id, date, status, marked_by) VALUES (%s, %s, %s, 'absent', %s)",
            (stu1_id, course_dsa_id, date(2026, 7, 27), fac1_id)
        )
        # Seed attendance for Web course (Student 1) - Present twice
        execute_db(
            "INSERT INTO attendance (student_id, course_id, date, status, marked_by) VALUES (%s, %s, %s, 'present', %s)",
            (stu1_id, course_web_id, date(2026, 7, 21), fac1_id)
        )
        execute_db(
            "INSERT INTO attendance (student_id, course_id, date, status, marked_by) VALUES (%s, %s, %s, 'present', %s)",
            (stu1_id, course_web_id, date(2026, 7, 23), fac1_id)
        )
        # Seed attendance for Thermo (Student 2) - Present once, late once
        execute_db(
            "INSERT INTO attendance (student_id, course_id, date, status, marked_by) VALUES (%s, %s, %s, 'present', %s)",
            (stu2_id, course_thermo_id, date(2026, 7, 20), fac2_id)
        )
        execute_db(
            "INSERT INTO attendance (student_id, course_id, date, status, marked_by) VALUES (%s, %s, %s, 'late', %s)",
            (stu2_id, course_thermo_id, date(2026, 7, 24), fac2_id)
        )

        # H. Seed Marks
        # Student 1 Marks
        execute_db(
            "INSERT INTO marks (student_id, course_id, exam_type, marks_obtained, max_marks, grade, uploaded_by) VALUES (%s, %s, 'Midterm', 88.0, 100.0, 'A', %s)",
            (stu1_id, course_dsa_id, fac1_id)
        )
        execute_db(
            "INSERT INTO marks (student_id, course_id, exam_type, marks_obtained, max_marks, grade, uploaded_by) VALUES (%s, %s, 'Assignment 1', 9.5, 10.0, 'O', %s)",
            (stu1_id, course_dsa_id, fac1_id)
        )
        execute_db(
            "INSERT INTO marks (student_id, course_id, exam_type, marks_obtained, max_marks, grade, uploaded_by) VALUES (%s, %s, 'Midterm', 82.0, 100.0, 'A', %s)",
            (stu1_id, course_web_id, fac1_id)
        )
        # Student 2 Marks
        execute_db(
            "INSERT INTO marks (student_id, course_id, exam_type, marks_obtained, max_marks, grade, uploaded_by) VALUES (%s, %s, 'Midterm', 74.0, 100.0, 'B+', %s)",
            (stu2_id, course_thermo_id, fac2_id)
        )

        # I. Seed Fees
        # Student 1 Fee (CS) - Part Paid
        execute_db(
            "INSERT INTO fees (student_id, amount_total, amount_paid, due_date, status, payment_date, receipt_number) VALUES (%s, %s, %s, %s, 'partial', %s, %s)",
            (stu1_id, 25000.00, 15000.00, date(2026, 9, 15), datetime(2026, 8, 2, 10, 15, 0), "REC-CSE-2026-001")
        )
        # Student 2 Fee (ME) - Unpaid
        execute_db(
            "INSERT INTO fees (student_id, amount_total, amount_paid, due_date, status, payment_date, receipt_number) VALUES (%s, %s, %s, %s, 'unpaid', NULL, NULL)",
            (stu2_id, 23000.00, 0.00, date(2026, 9, 15))
        )

        # J. Seed Notifications
        execute_db(
            "INSERT INTO notifications (title, message, target_role, created_by) VALUES (%s, %s, 'all', %s)",
            ("Welcome to the New Academic Semester", "Welcome back, students and faculty! The new academic session begins this month. Please make sure to check your timetables and pay fee dues before the deadline.", admin_id)
        )
        execute_db(
            "INSERT INTO notifications (title, message, target_role, created_by) VALUES (%s, %s, 'faculty', %s)",
            ("Faculty Meeting: Curriculum Review", "A meeting is scheduled for all faculty members on Wednesday at 3:00 PM in the Conference Hall to review the upcoming semester's syllabus.", admin_id)
        )
        execute_db(
            "INSERT INTO notifications (title, message, target_role, created_by) VALUES (%s, %s, 'student', %s)",
            ("Scholarship Form Submission Open", "Eligible students can submit applications for the merit-based scholarship program via the admin office until August 25th.", admin_id)
        )

        logger.info("Database seeding completed successfully.")
    except Error as e:
        logger.error(f"Error seeding database: {e}")
        raise e
