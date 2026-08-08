import os
import logging
from datetime import datetime, date, time
from io import BytesIO
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort, send_from_directory, send_file
import pandas as pd
from fpdf import FPDF

class ERPPDF(FPDF):
    def header(self):
        self.set_text_color(79, 70, 229)
        self.set_font("Helvetica", "B", 18)
        self.cell(0, 10, "EduERP Portal Academic Report", border=0, ln=1, align="C")
        self.set_text_color(100, 116, 139)
        self.set_font("Helvetica", "", 9)
        self.cell(0, 5, f"Generated on {date.today()}", border=0, ln=1, align="C")
        self.ln(10)
        
    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}} - EduERP System", border=0, align="C")


from config import Config
from db import query_db, execute_db, init_db

# Configure Logger
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Initialize Flask
app = Flask(__name__)
app.config.from_object(Config)

# Allowed files check
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS

# Custom static files loader for uploads directory
@app.route('/uploads/<filename>')
def serve_upload(filename):
    return send_from_directory(Config.UPLOAD_FOLDER, filename)

# Custom Error Handlers
@app.errorhandler(404)
def page_not_found(e):
    return render_template('index.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    logger.error(f"Internal server error handler triggered: {e}")
    return render_template('index.html'), 500

# Authentication Decorators
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Session expired or unauthorized access. Please log in.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(*roles):
    from functools import wraps
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_id' not in session:
                flash('Please log in first.', 'warning')
                return redirect(url_for('login'))
            if session.get('role') not in roles:
                flash('Permission Denied. You do not have credentials for this page.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Email Simulation Logger
def send_email_simulation(to_email, subject, message_body):
    """Simulates email delivery by generating server logger traces."""
    if session.get('email_notif', True):
        logger.info("=== SIMULATED SMTP EMAIL NOTIFICATION SENT ===")
        logger.info(f"Recipient: {to_email}")
        logger.info(f"Subject: {subject}")
        logger.info(f"Body: {message_body}")
        logger.info("==============================================")

# ==================== MAIN ROUTES ====================

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = query_db("SELECT * FROM users WHERE username = %s", (username,), one=True)
        if user and check_password_hash(user['password_hash'], password):
            session.clear()
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            session['email'] = user['email']
            session['created_at'] = user['created_at'].strftime('%Y-%m-%d')
            session['email_notif'] = True
            
            flash(f"Welcome back, {user['username']}! Signed in as {user['role'].upper()}.", "success")
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid credentials or role specification. Try again.", "danger")
            
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role')
        
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        identifier = request.form.get('identifier')  # Roll number or Employee ID
        department_id = request.form.get('department_id')
        gender = request.form.get('gender')
        dob = request.form.get('dob')
        phone = request.form.get('phone')
        address = request.form.get('address')
        cond_value = request.form.get('cond_value') # Admission date or designation
        
        # Check if username or email exists
        user_exists = query_db("SELECT id FROM users WHERE username = %s OR email = %s", (username, email))
        if user_exists:
            flash("Username or Email already registered in system.", "danger")
            return redirect(url_for('register'))
            
        try:
            # Create user account
            pw_hash = generate_password_hash(password)
            user_id = execute_db(
                "INSERT INTO users (username, password_hash, email, role) VALUES (%s, %s, %s, %s)",
                (username, pw_hash, email, role)
            )
            
            if role == 'student':
                execute_db(
                    "INSERT INTO students (user_id, roll_number, first_name, last_name, gender, dob, phone, address, department_id, admission_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (user_id, identifier, first_name, last_name, gender, dob or None, phone, address, department_id, cond_value)
                )
            elif role == 'faculty':
                execute_db(
                    "INSERT INTO faculty (user_id, employee_id, first_name, last_name, gender, dob, phone, address, designation, department_id, hire_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (user_id, identifier, first_name, last_name, gender, dob or None, phone, address, cond_value, department_id, date.today())
                )
            
            flash("Registration successful. Account pending system administrator confirmation.", "success")
            send_email_simulation(email, "EduERP Portal Registration Success", f"Hello {first_name}, your account creation request was successfully received.")
            return redirect(url_for('login'))
        except Exception as e:
            logger.error(f"Error registering user: {e}")
            flash("Database error during registration. Verify credentials.", "danger")
            
    depts = query_db("SELECT id, name, code FROM departments ORDER BY name")
    return render_template('register.html', departments=depts)

@app.route('/logout')
def logout():
    session.clear()
    flash("Successfully signed out.", "info")
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    role = session.get('role')
    user_id = session.get('user_id')
    
    stats = {}
    notifications = query_db(
        "SELECT n.*, u.username as author_name FROM notifications n JOIN users u ON n.created_by = u.id WHERE n.target_role IN ('all', %s) ORDER BY n.created_at DESC LIMIT 5",
        (role,)
    )
    
    # Format notifications timestamp
    for note in notifications:
        note['created_at'] = note['created_at'].strftime('%Y-%m-%d %H:%M')

    if role == 'admin':
        stats['total_students'] = query_db("SELECT COUNT(*) as count FROM students", one=True)['count']
        stats['total_faculty'] = query_db("SELECT COUNT(*) as count FROM faculty", one=True)['count']
        stats['total_departments'] = query_db("SELECT COUNT(*) as count FROM departments", one=True)['count']
        stats['fees_collected'] = query_db("SELECT SUM(amount_paid) as sum FROM fees", one=True)['sum'] or 0.0
        
        # Load charts payload - student count per department
        dept_data = query_db(
            "SELECT d.code, COUNT(s.id) as count FROM departments d LEFT JOIN students s ON d.id = s.department_id GROUP BY d.id"
        )
        stats['chart_labels'] = [d['code'] for d in dept_data]
        stats['chart_data'] = [d['count'] for d in dept_data]
        
    elif role == 'faculty':
        fac = query_db("SELECT id FROM faculty WHERE user_id = %s", (user_id,), one=True)
        if fac:
            fac_id = fac['id']
            # Assigned courses count (courses taught by faculty in timetable)
            stats['total_courses'] = query_db(
                "SELECT COUNT(DISTINCT course_id) as count FROM timetable WHERE faculty_id = %s", (fac_id,), one=True
            )['count']
            # Total lecture hours (1.5 hrs per timetable entry slot)
            slots_count = query_db("SELECT COUNT(*) as count FROM timetable WHERE faculty_id = %s", (fac_id,), one=True)['count']
            stats['total_class_hours'] = slots_count * 1.5
            # Total unique students taught
            stats['total_students'] = query_db(
                "SELECT COUNT(DISTINCT s.id) as count FROM students s JOIN courses c ON s.department_id = c.department_id JOIN timetable t ON c.id = t.course_id WHERE t.faculty_id = %s",
                (fac_id,), one=True
            )['count']
            # Timetable matrix list
            stats['schedule_list'] = query_db(
                "SELECT t.*, c.name as course_name, c.code as course_code FROM timetable t JOIN courses c ON t.course_id = c.id WHERE t.faculty_id = %s ORDER BY FIELD(t.day_of_week, 'Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'), t.start_time",
                (fac_id,)
            )
            # Format times
            for slot in stats['schedule_list']:
                # Convert start_time/end_time which could be timedelta to time string representation
                slot['start_time'] = str(slot['start_time'])[:-3]
                slot['end_time'] = str(slot['end_time'])[:-3]
        else:
            stats = {'total_courses': 0, 'total_class_hours': 0, 'total_students': 0, 'schedule_list': []}
            
    elif role == 'student':
        stu = query_db("SELECT id, department_id FROM students WHERE user_id = %s", (user_id,), one=True)
        if stu:
            stu_id = stu['id']
            dept_id = stu['department_id']
            
            # Attendance percentages
            att_records = query_db("SELECT status FROM attendance WHERE student_id = %s", (stu_id,))
            if att_records:
                present = sum(1 for r in att_records if r['status'] in ('present', 'late'))
                stats['attendance_pct'] = (present / len(att_records)) * 100
            else:
                stats['attendance_pct'] = 100.0
                
            stats['total_courses'] = query_db("SELECT COUNT(*) as count FROM courses WHERE department_id = %s", (dept_id,), one=True)['count']
            
            # Pending fees balance
            fee_bal = query_db("SELECT SUM(amount_total - amount_paid) as bal FROM fees WHERE student_id = %s", (stu_id,), one=True)
            stats['pending_fees'] = fee_bal['bal'] or 0.0
            
            # Performance analysis for Chart.js
            marks = query_db(
                "SELECT c.code as course_code, AVG(m.marks_obtained/m.max_marks*100) as avg_pct FROM marks m JOIN courses c ON m.course_id = c.id WHERE m.student_id = %s GROUP BY m.course_id",
                (stu_id,)
            )
            stats['has_marks'] = len(marks) > 0
            stats['chart_labels'] = [row['course_code'] for row in marks]
            stats['chart_data'] = [float(row['avg_pct']) for row in marks]
        else:
            stats = {'attendance_pct': 0.0, 'total_courses': 0, 'pending_fees': 0.0, 'has_marks': False}
            
    return render_template('dashboard.html', stats=stats, notifications=notifications)

@app.route('/post_announcement', methods=['POST'])
@role_required('admin')
def post_announcement():
    title = request.form.get('title')
    target_role = request.form.get('target_role')
    message = request.form.get('message')
    user_id = session.get('user_id')
    
    try:
        execute_db(
            "INSERT INTO notifications (title, message, target_role, created_by) VALUES (%s, %s, %s, %s)",
            (title, message, target_role, user_id)
        )
        flash("Notification announcement published to dashboard.", "success")
    except Exception as e:
        logger.error(f"Error posting announcement: {e}")
        flash("Failed to save announcement.", "danger")
        
    return redirect(url_for('dashboard'))

# ==================== STUDENT DIRECTORY DIRECT OPERATIONS (ADMIN) ====================

@app.route('/admin/students')
@role_required('admin')
def admin_students():
    search = request.args.get('search', '')
    dept_filter = request.args.get('dept_filter', '')
    page = int(request.args.get('page', 1))
    per_page = 10
    offset = (page - 1) * per_page
    
    # Query building with parameters
    query = """
        SELECT s.*, u.email, d.code as dept_code, d.name as dept_name 
        FROM students s 
        JOIN users u ON s.user_id = u.id 
        JOIN departments d ON s.department_id = d.id
        WHERE 1=1
    """
    params = []
    
    if search:
        query += " AND (s.first_name LIKE %s OR s.last_name LIKE %s OR s.roll_number LIKE %s OR u.email LIKE %s)"
        search_wild = f"%{search}%"
        params.extend([search_wild, search_wild, search_wild, search_wild])
        
    if dept_filter:
        query += " AND s.department_id = %s"
        params.append(dept_filter)
        
    # Get total count for pagination
    count_query = f"SELECT COUNT(*) as count FROM ({query}) as sub"
    total_records = query_db(count_query, params, one=True)['count']
    total_pages = (total_records + per_page - 1) // per_page
    
    # Append limit and offset
    query += " ORDER BY s.roll_number LIMIT %s OFFSET %s"
    params.extend([per_page, offset])
    
    students_list = query_db(query, params)
    
    # Load departments list for options
    departments = query_db("SELECT id, name, code FROM departments ORDER BY name")
    
    return render_template('students.html', 
                           students=students_list, 
                           departments=departments, 
                           search=search, 
                           dept_filter=dept_filter, 
                           page=page, 
                           total_pages=total_pages)

@app.route('/admin/students/add', methods=['POST'])
@role_required('admin')
def admin_add_student():
    username = request.form.get('username')
    email = request.form.get('email')
    password = request.form.get('password')
    first_name = request.form.get('first_name')
    last_name = request.form.get('last_name')
    roll_number = request.form.get('roll_number')
    department_id = request.form.get('department_id')
    gender = request.form.get('gender')
    dob = request.form.get('dob')
    phone = request.form.get('phone')
    address = request.form.get('address')
    admission_date = request.form.get('admission_date')
    
    user_check = query_db("SELECT id FROM users WHERE username = %s OR email = %s", (username, email))
    if user_check:
        flash("Username or Email already registered.", "danger")
        return redirect(url_for('admin_students'))
        
    try:
        # Insert user login account
        pw_hash = generate_password_hash(password)
        user_id = execute_db(
            "INSERT INTO users (username, password_hash, email, role) VALUES (%s, %s, %s, 'student')",
            (username, pw_hash, email)
        )
        # Insert student record details
        execute_db(
            "INSERT INTO students (user_id, roll_number, first_name, last_name, gender, dob, phone, address, department_id, admission_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (user_id, roll_number, first_name, last_name, gender, dob or None, phone, address, department_id, admission_date)
        )
        flash("Student profile created successfully.", "success")
    except Exception as e:
        logger.error(f"Error creating student: {e}")
        flash("Database insertion error.", "danger")
        
    return redirect(url_for('admin_students'))

@app.route('/admin/students/edit_submit', methods=['POST'])
@role_required('admin')
def admin_edit_student_submit():
    student_id = request.form.get('id')
    first_name = request.form.get('first_name')
    last_name = request.form.get('last_name')
    department_id = request.form.get('department_id')
    gender = request.form.get('gender')
    dob = request.form.get('dob')
    phone = request.form.get('phone')
    address = request.form.get('address')
    admission_date = request.form.get('admission_date')
    
    try:
        execute_db(
            "UPDATE students SET first_name=%s, last_name=%s, department_id=%s, gender=%s, dob=%s, phone=%s, address=%s, admission_date=%s WHERE id=%s",
            (first_name, last_name, department_id, gender, dob or None, phone, address, admission_date, student_id)
        )
        flash("Student credentials updated.", "success")
    except Exception as e:
        logger.error(f"Error updating student: {e}")
        flash("Failed to update student.", "danger")
        
    return redirect(url_for('admin_students'))

@app.route('/admin/students/delete/<int:id>', methods=['POST'])
@role_required('admin')
def admin_delete_student(id):
    student = query_db("SELECT user_id FROM students WHERE id = %s", (id,), one=True)
    if student:
        try:
            execute_db("DELETE FROM users WHERE id = %s", (student['user_id'],))
            flash("Student profile deleted successfully.", "success")
        except Exception as e:
            logger.error(f"Error deleting student user: {e}")
            flash("Failed to delete student.", "danger")
    return redirect(url_for('admin_students'))

# ==================== FACULTY DIRECTORY DIRECT OPERATIONS (ADMIN) ====================

@app.route('/admin/faculty')
@role_required('admin')
def admin_faculty():
    search = request.args.get('search', '')
    dept_filter = request.args.get('dept_filter', '')
    page = int(request.args.get('page', 1))
    per_page = 10
    offset = (page - 1) * per_page
    
    query = """
        SELECT f.*, u.email, d.code as dept_code, d.name as dept_name 
        FROM faculty f 
        JOIN users u ON f.user_id = u.id 
        JOIN departments d ON f.department_id = d.id
        WHERE 1=1
    """
    params = []
    
    if search:
        query += " AND (f.first_name LIKE %s OR f.last_name LIKE %s OR f.employee_id LIKE %s OR u.email LIKE %s)"
        search_wild = f"%{search}%"
        params.extend([search_wild, search_wild, search_wild, search_wild])
        
    if dept_filter:
        query += " AND f.department_id = %s"
        params.append(dept_filter)
        
    count_query = f"SELECT COUNT(*) as count FROM ({query}) as sub"
    total_records = query_db(count_query, params, one=True)['count']
    total_pages = (total_records + per_page - 1) // per_page
    
    query += " ORDER BY f.employee_id LIMIT %s OFFSET %s"
    params.extend([per_page, offset])
    
    faculty_list = query_db(query, params)
    departments = query_db("SELECT id, name, code FROM departments ORDER BY name")
    
    return render_template('faculty.html', 
                           faculty=faculty_list, 
                           departments=departments, 
                           search=search, 
                           dept_filter=dept_filter, 
                           page=page, 
                           total_pages=total_pages)

@app.route('/admin/faculty/add', methods=['POST'])
@role_required('admin')
def admin_add_faculty():
    username = request.form.get('username')
    email = request.form.get('email')
    password = request.form.get('password')
    first_name = request.form.get('first_name')
    last_name = request.form.get('last_name')
    employee_id = request.form.get('employee_id')
    designation = request.form.get('designation')
    department_id = request.form.get('department_id')
    gender = request.form.get('gender')
    dob = request.form.get('dob')
    phone = request.form.get('phone')
    address = request.form.get('address')
    hire_date = request.form.get('hire_date')
    
    user_check = query_db("SELECT id FROM users WHERE username = %s OR email = %s", (username, email))
    if user_check:
        flash("Username or Email already registered.", "danger")
        return redirect(url_for('admin_faculty'))
        
    try:
        pw_hash = generate_password_hash(password)
        user_id = execute_db(
            "INSERT INTO users (username, password_hash, email, role) VALUES (%s, %s, %s, 'faculty')",
            (username, pw_hash, email)
        )
        execute_db(
            "INSERT INTO faculty (user_id, employee_id, first_name, last_name, gender, dob, phone, address, designation, department_id, hire_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (user_id, employee_id, first_name, last_name, gender, dob or None, phone, address, designation, department_id, hire_date)
        )
        flash("Faculty profile created successfully.", "success")
    except Exception as e:
        logger.error(f"Error creating faculty: {e}")
        flash("Database insertion error.", "danger")
        
    return redirect(url_for('admin_faculty'))

@app.route('/admin/faculty/edit_submit', methods=['POST'])
@role_required('admin')
def admin_edit_faculty_submit():
    faculty_id = request.form.get('id')
    first_name = request.form.get('first_name')
    last_name = request.form.get('last_name')
    designation = request.form.get('designation')
    department_id = request.form.get('department_id')
    gender = request.form.get('gender')
    dob = request.form.get('dob')
    phone = request.form.get('phone')
    address = request.form.get('address')
    hire_date = request.form.get('hire_date')
    
    try:
        execute_db(
            "UPDATE faculty SET first_name=%s, last_name=%s, designation=%s, department_id=%s, gender=%s, dob=%s, phone=%s, address=%s, hire_date=%s WHERE id=%s",
            (first_name, last_name, designation, department_id, gender, dob or None, phone, address, hire_date, faculty_id)
        )
        flash("Faculty records updated.", "success")
    except Exception as e:
        logger.error(f"Error updating faculty: {e}")
        flash("Failed to update faculty member.", "danger")
        
    return redirect(url_for('admin_faculty'))

@app.route('/admin/faculty/delete/<int:id>', methods=['POST'])
@role_required('admin')
def admin_delete_faculty(id):
    fac = query_db("SELECT user_id FROM faculty WHERE id = %s", (id,), one=True)
    if fac:
        try:
            execute_db("DELETE FROM users WHERE id = %s", (fac['user_id'],))
            flash("Faculty profile deleted successfully.", "success")
        except Exception as e:
            logger.error(f"Error deleting faculty user: {e}")
            flash("Failed to delete faculty member.", "danger")
    return redirect(url_for('admin_faculty'))

# ==================== COURSES & DEPARTMENTS MANAGEMENT (ADMIN) ====================

@app.route('/admin/courses')
@role_required('admin')
def admin_courses():
    departments = query_db("SELECT * FROM departments ORDER BY name")
    courses = query_db(
        "SELECT c.*, d.name as dept_name FROM courses c JOIN departments d ON c.department_id = d.id ORDER BY c.code"
    )
    return render_template('courses.html', departments=departments, courses=courses)

@app.route('/admin/departments/add', methods=['POST'])
@role_required('admin')
def admin_add_department():
    name = request.form.get('name')
    code = request.form.get('code')
    description = request.form.get('description')
    
    try:
        execute_db("INSERT INTO departments (name, code, description) VALUES (%s, %s, %s)", (name, code, description))
        flash("Academic Department created successfully.", "success")
    except Exception as e:
        logger.error(f"Error creating department: {e}")
        flash("Failed to create department. Code/Name must be unique.", "danger")
    return redirect(url_for('admin_courses'))

@app.route('/admin/departments/delete/<int:id>', methods=['POST'])
@role_required('admin')
def admin_delete_department(id):
    try:
        execute_db("DELETE FROM departments WHERE id = %s", (id,))
        flash("Department deleted successfully.", "success")
    except Exception as e:
        logger.error(f"Error deleting department: {e}")
        flash("Cannot delete department with active constraints.", "danger")
    return redirect(url_for('admin_courses'))

@app.route('/admin/courses/add', methods=['POST'])
@role_required('admin')
def admin_add_course():
    name = request.form.get('name')
    code = request.form.get('code')
    department_id = request.form.get('department_id')
    credits = request.form.get('credits')
    
    try:
        execute_db(
            "INSERT INTO courses (name, code, department_id, credits) VALUES (%s, %s, %s, %s)",
            (name, code, department_id, credits)
        )
        flash("Course added to registry.", "success")
    except Exception as e:
        logger.error(f"Error creating course: {e}")
        flash("Failed to register course. Code must be unique.", "danger")
    return redirect(url_for('admin_courses'))

@app.route('/admin/courses/delete/<int:id>', methods=['POST'])
@role_required('admin')
def admin_delete_course(id):
    try:
        execute_db("DELETE FROM courses WHERE id = %s", (id,))
        flash("Course subject deleted.", "success")
    except Exception as e:
        logger.error(f"Error deleting course: {e}")
        flash("Database deletion error.", "danger")
    return redirect(url_for('admin_courses'))

# ==================== TIMETABLES ROUTES ====================

@app.route('/timetable')
@login_required
def timetable():
    role = session.get('role')
    user_id = session.get('user_id')
    
    slots = []
    courses = []
    faculty_list = []
    
    if role == 'admin':
        # Admin views all slots
        slots = query_db(
            "SELECT t.*, c.name as course_name, c.code as course_code, f.first_name as fac_first, f.last_name as fac_last FROM timetable t JOIN courses c ON t.course_id = c.id JOIN faculty f ON t.faculty_id = f.id ORDER BY t.start_time"
        )
        courses = query_db("SELECT id, name, code FROM courses ORDER BY code")
        faculty_list = query_db(
            "SELECT f.id, f.first_name, f.last_name, d.code as dept_code FROM faculty f JOIN departments d ON f.department_id = d.id"
        )
        
    elif role == 'faculty':
        fac = query_db("SELECT id FROM faculty WHERE user_id = %s", (user_id,), one=True)
        if fac:
            slots = query_db(
                "SELECT t.*, c.name as course_name, c.code as course_code, f.first_name as fac_first, f.last_name as fac_last FROM timetable t JOIN courses c ON t.course_id = c.id JOIN faculty f ON t.faculty_id = f.id WHERE t.faculty_id = %s ORDER BY t.start_time",
                (fac['id'],)
            )
            
    elif role == 'student':
        stu = query_db("SELECT id, department_id FROM students WHERE user_id = %s", (user_id,), one=True)
        if stu:
            # Students view timetable of courses in their department
            slots = query_db(
                "SELECT t.*, c.name as course_name, c.code as course_code, f.first_name as fac_first, f.last_name as fac_last FROM timetable t JOIN courses c ON t.course_id = c.id JOIN faculty f ON t.faculty_id = f.id WHERE c.department_id = %s ORDER BY t.start_time",
                (stu['department_id'],)
            )
            
    # Format times for display in matrix
    for s in slots:
        s['start_time'] = str(s['start_time'])[:-3]
        s['end_time'] = str(s['end_time'])[:-3]
        
    return render_template('timetable.html', slots=slots, courses=courses, faculty_list=faculty_list)

@app.route('/admin/timetable/add', methods=['POST'])
@role_required('admin')
def admin_add_timetable():
    course_id = request.form.get('course_id')
    faculty_id = request.form.get('faculty_id')
    day_of_week = request.form.get('day_of_week')
    start_time = request.form.get('start_time')
    end_time = request.form.get('end_time')
    classroom = request.form.get('classroom')
    
    # Conflict checks:
    # 1. Classroom overlap on same day & time
    room_conflict = query_db(
        "SELECT id FROM timetable WHERE day_of_week = %s AND classroom = %s AND NOT (%s >= end_time OR %s <= start_time)",
        (day_of_week, classroom, start_time, end_time)
    )
    if room_conflict:
        flash(f"Timetable Conflict: Classroom '{classroom}' is already occupied at this time slot.", "danger")
        return redirect(url_for('timetable'))
        
    # 2. Lecturer overlap on same day & time
    fac_conflict = query_db(
        "SELECT id FROM timetable WHERE day_of_week = %s AND faculty_id = %s AND NOT (%s >= end_time OR %s <= start_time)",
        (day_of_week, faculty_id, start_time, end_time)
    )
    if fac_conflict:
        flash("Timetable Conflict: Faculty instructor is already scheduled for another class during this time.", "danger")
        return redirect(url_for('timetable'))
        
    try:
        execute_db(
            "INSERT INTO timetable (course_id, faculty_id, day_of_week, start_time, end_time, classroom) VALUES (%s, %s, %s, %s, %s, %s)",
            (course_id, faculty_id, day_of_week, start_time, end_time, classroom)
        )
        flash("Lecture class scheduled successfully.", "success")
    except Exception as e:
        logger.error(f"Error adding timetable slot: {e}")
        flash("Database insertion error.", "danger")
        
    return redirect(url_for('timetable'))

@app.route('/admin/timetable/delete/<int:id>', methods=['POST'])
@role_required('admin')
def admin_delete_timetable(id):
    try:
        execute_db("DELETE FROM timetable WHERE id = %s", (id,))
        flash("Scheduled class slot removed.", "success")
    except Exception as e:
        logger.error(f"Error deleting timetable slot: {e}")
        flash("Failed to delete slot.", "danger")
    return redirect(url_for('timetable'))

# ==================== ATTENDANCE ROSTERS ====================

@app.route('/attendance')
@login_required
def attendance():
    role = session.get('role')
    user_id = session.get('user_id')
    
    if role == 'faculty':
        fac = query_db("SELECT id, department_id FROM faculty WHERE user_id = %s", (user_id,), one=True)
        if not fac:
            flash("Profile link error.", "danger")
            return redirect(url_for('dashboard'))
            
        fac_id = fac['id']
        dept_id = fac['department_id']
        
        # Load courses assigned to this department
        courses = query_db("SELECT id, name, code FROM courses WHERE department_id = %s ORDER BY code", (dept_id,))
        
        selected_course_id = request.args.get('course_id', '')
        selected_date = request.args.get('date', date.today().strftime('%Y-%m-%d'))
        
        students = []
        active_course = None
        
        if selected_course_id:
            active_course = query_db("SELECT code, name FROM courses WHERE id = %s", (selected_course_id,), one=True)
            # Load student roster list with attendance status for that date if marked previously
            students = query_db(
                """
                SELECT s.id, s.first_name, s.last_name, s.roll_number, d.code as dept_code, a.status as att_status
                FROM students s
                JOIN departments d ON s.department_id = d.id
                LEFT JOIN attendance a ON s.id = a.student_id AND a.course_id = %s AND a.date = %s
                WHERE s.department_id = %s
                ORDER BY s.roll_number
                """,
                (selected_course_id, selected_date, dept_id)
            )
            
        return render_template('attendance.html', 
                               courses=courses, 
                               students=students, 
                               selected_course_id=selected_course_id, 
                               selected_date=selected_date,
                               active_course=active_course)
                               
    elif role == 'student':
        stu = query_db("SELECT id FROM students WHERE user_id = %s", (user_id,), one=True)
        if not stu:
            flash("Profile record error.", "danger")
            return redirect(url_for('dashboard'))
            
        stu_id = stu['id']
        
        # Fetch attendance summaries per course
        summary = query_db(
            """
            SELECT c.code as course_code, c.name as course_name,
                   COUNT(a.id) as total,
                   SUM(CASE WHEN a.status IN ('present', 'late') THEN 1 ELSE 0 END) as present,
                   (SUM(CASE WHEN a.status IN ('present', 'late') THEN 1 ELSE 0 END) / COUNT(a.id) * 100) as pct
            FROM attendance a
            JOIN courses c ON a.course_id = c.id
            WHERE a.student_id = %s
            GROUP BY a.course_id
            """,
            (stu_id,)
        )
        
        # Fetch detailed transaction logs
        logs = query_db(
            """
            SELECT a.date, a.status, c.code as course_code, c.name as course_name, f.first_name as faculty_first, f.last_name as faculty_last
            FROM attendance a
            JOIN courses c ON a.course_id = c.id
            JOIN faculty f ON a.marked_by = f.id
            WHERE a.student_id = %s
            ORDER BY a.date DESC
            """,
            (stu_id,)
        )
        
        return render_template('attendance.html', summary=summary, logs=logs)
        
    return redirect(url_for('dashboard'))

@app.route('/attendance/mark', methods=['POST'])
@role_required('faculty')
def mark_attendance_submit():
    course_id = request.form.get('course_id')
    att_date = request.form.get('date')
    user_id = session.get('user_id')
    
    fac = query_db("SELECT id FROM faculty WHERE user_id = %s", (user_id,), one=True)
    if not fac:
        flash("Unauthorized action.", "danger")
        return redirect(url_for('dashboard'))
        
    fac_id = fac['id']
    
    # Roster students to iterate keys
    students = query_db(
        "SELECT s.id, u.email FROM students s JOIN users u ON s.user_id = u.id WHERE s.department_id = (SELECT department_id FROM courses WHERE id = %s)",
        (course_id,)
    )
    
    absentees_emails = []
    
    for stu in students:
        status_key = f"status_{stu['id']}"
        status = request.form.get(status_key, 'present')
        
        try:
            # Perform upsert using REPLACE INTO or SELECT checking
            exists = query_db("SELECT id FROM attendance WHERE student_id = %s AND course_id = %s AND date = %s", (stu['id'], course_id, att_date), one=True)
            if exists:
                execute_db(
                    "UPDATE attendance SET status = %s, marked_by = %s WHERE id = %s",
                    (status, fac_id, exists['id'])
                )
            else:
                execute_db(
                    "INSERT INTO attendance (student_id, course_id, date, status, marked_by) VALUES (%s, %s, %s, %s, %s)",
                    (stu['id'], course_id, att_date, status, fac_id)
                )
                
            if status == 'absent':
                absentees_emails.append(stu['email'])
        except Exception as e:
            logger.error(f"Error marking attendance for student {stu['id']}: {e}")
            
    # Send simulated emails to absentees
    course_info = query_db("SELECT code FROM courses WHERE id = %s", (course_id,), one=True)
    for email in absentees_emails:
        send_email_simulation(
            email, 
            "Absence Alert notification", 
            f"You were marked ABSENT for Class {course_info['code']} on date {att_date}. Please contact the department."
        )
        
    flash("Daily attendance logs compiled successfully.", "success")
    return redirect(url_for('attendance', course_id=course_id, date=att_date))

# ==================== MARKS SCORECARDS ====================

@app.route('/marks')
@login_required
def marks():
    role = session.get('role')
    user_id = session.get('user_id')
    
    if role == 'faculty':
        fac = query_db("SELECT id, department_id FROM faculty WHERE user_id = %s", (user_id,), one=True)
        if not fac:
            return redirect(url_for('dashboard'))
            
        fac_id = fac['id']
        dept_id = fac['department_id']
        
        courses = query_db("SELECT id, name, code FROM courses WHERE department_id = %s ORDER BY code", (dept_id,))
        
        selected_course_id = request.args.get('course_id', '')
        selected_exam = request.args.get('exam_type', '')
        
        students = []
        active_course = None
        
        if selected_course_id and selected_exam:
            active_course = query_db("SELECT code, name FROM courses WHERE id = %s", (selected_course_id,), one=True)
            # Roster students and join existing grades if uploaded
            students = query_db(
                """
                SELECT s.id, s.first_name, s.last_name, s.roll_number, d.code as dept_code,
                       m.marks_obtained, m.max_marks, m.grade
                FROM students s
                JOIN departments d ON s.department_id = d.id
                LEFT JOIN marks m ON s.id = m.student_id AND m.course_id = %s AND m.exam_type = %s
                WHERE s.department_id = %s
                ORDER BY s.roll_number
                """,
                (selected_course_id, selected_exam, dept_id)
            )
            
        return render_template('marks.html',
                               courses=courses,
                               students=students,
                               selected_course_id=selected_course_id,
                               selected_exam=selected_exam,
                               active_course=active_course)
                               
    elif role == 'student':
        stu = query_db("SELECT id FROM students WHERE user_id = %s", (user_id,), one=True)
        if not stu:
            return redirect(url_for('dashboard'))
            
        stu_id = stu['id']
        
        # Load marks list
        marks_list = query_db(
            """
            SELECT m.*, c.name as course_name, c.code as course_code
            FROM marks m
            JOIN courses c ON m.course_id = c.id
            WHERE m.student_id = %s
            ORDER BY c.code
            """,
            (stu_id,)
        )
        
        # Calculate summary statistics
        stats = {'total_courses': len(set(row['course_code'] for row in marks_list))}
        if marks_list:
            total_obtained = sum(float(row['marks_obtained']) for row in marks_list)
            total_max = sum(float(row['max_marks']) for row in marks_list)
            stats['avg_percentage'] = (total_obtained / total_max * 100) if total_max > 0 else 0.0
        else:
            stats['avg_percentage'] = 0.0
            
        return render_template('marks.html', marks=marks_list, stats=stats)
        
    return redirect(url_for('dashboard'))

@app.route('/marks/upload', methods=['POST'])
@role_required('faculty')
def upload_marks_submit():
    course_id = request.form.get('course_id')
    exam_type = request.form.get('exam_type')
    user_id = session.get('user_id')
    
    fac = query_db("SELECT id FROM faculty WHERE user_id = %s", (user_id,), one=True)
    if not fac:
        return redirect(url_for('dashboard'))
        
    fac_id = fac['id']
    
    students = query_db(
        "SELECT s.id, u.email, s.first_name FROM students s JOIN users u ON s.user_id = u.id WHERE s.department_id = (SELECT department_id FROM courses WHERE id = %s)",
        (course_id,)
    )
    
    course_info = query_db("SELECT code FROM courses WHERE id = %s", (course_id,), one=True)
    
    for stu in students:
        marks_key = f"marks_{stu['id']}"
        max_key = f"max_{stu['id']}"
        grade_key = f"grade_{stu['id']}"
        
        marks_obtained = request.form.get(marks_key)
        max_marks = request.form.get(max_key)
        grade = request.form.get(grade_key)
        
        if not marks_obtained or not max_marks:
            continue
            
        try:
            exists = query_db("SELECT id FROM marks WHERE student_id = %s AND course_id = %s AND exam_type = %s", (stu['id'], course_id, exam_type), one=True)
            if exists:
                execute_db(
                    "UPDATE marks SET marks_obtained = %s, max_marks = %s, grade = %s, uploaded_by = %s WHERE id = %s",
                    (marks_obtained, max_marks, grade, fac_id, exists['id'])
                )
            else:
                execute_db(
                    "INSERT INTO marks (student_id, course_id, exam_type, marks_obtained, max_marks, grade, uploaded_by) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (stu['id'], course_id, exam_type, marks_obtained, max_marks, grade, fac_id)
                )
                
            send_email_simulation(
                stu['email'],
                "Grades Publication notice",
                f"Hello {stu['first_name']}, your scorecard for {course_info['code']} ({exam_type}) has been published. Marks: {marks_obtained}/{max_marks} | Grade: {grade}."
            )
        except Exception as e:
            logger.error(f"Error uploading marks for student {stu['id']}: {e}")
            
    flash("Grades published and uploaded successfully.", "success")
    return redirect(url_for('marks', course_id=course_id, exam_type=exam_type))

# ==================== FEES TRANSACTION LOGS ====================

@app.route('/fees')
@login_required
def fees():
    role = session.get('role')
    user_id = session.get('user_id')
    
    if role == 'admin':
        search = request.args.get('search', '')
        status_filter = request.args.get('status_filter', '')
        
        query = """
            SELECT f.*, s.roll_number, s.first_name, s.last_name
            FROM fees f
            JOIN students s ON f.student_id = s.id
            WHERE 1=1
        """
        params = []
        
        if search:
            query += " AND (s.first_name LIKE %s OR s.last_name LIKE %s OR s.roll_number LIKE %s)"
            search_wild = f"%{search}%"
            params.extend([search_wild, search_wild, search_wild])
            
        if status_filter:
            query += " AND f.status = %s"
            params.append(status_filter)
            
        query += " ORDER BY f.due_date DESC"
        records = query_db(query, params)
        
        # Load lists for add modal options
        students_list = query_db("SELECT id, first_name, last_name, roll_number FROM students ORDER BY roll_number")
        
        return render_template('fees.html', records=records, students_list=students_list, search=search, status_filter=status_filter)
        
    elif role == 'student':
        stu = query_db("SELECT id FROM students WHERE user_id = %s", (user_id,), one=True)
        if not stu:
            return redirect(url_for('dashboard'))
            
        records = query_db("SELECT * FROM fees WHERE student_id = %s ORDER BY due_date DESC", (stu['id'],))
        return render_template('fees.html', records=records)
        
    return redirect(url_for('dashboard'))

@app.route('/fees/invoice', methods=['POST'])
@role_required('admin')
def admin_invoice_fee():
    student_id = request.form.get('student_id')
    amount_total = request.form.get('amount_total')
    due_date = request.form.get('due_date')
    
    try:
        execute_db(
            "INSERT INTO fees (student_id, amount_total, amount_paid, due_date, status) VALUES (%s, %s, 0.00, %s, 'unpaid')",
            (student_id, amount_total, due_date)
        )
        
        # Send simulation email to invoiced student
        stu_email = query_db("SELECT u.email FROM students s JOIN users u ON s.user_id = u.id WHERE s.id = %s", (student_id,), one=True)
        if stu_email:
            send_email_simulation(
                stu_email['email'],
                "Tuition Invoice Bill Issued",
                f"A new fee invoice (${amount_total}) has been generated for your account. Due Date: {due_date}."
            )
            
        flash("Tuition invoice recorded successfully.", "success")
    except Exception as e:
        logger.error(f"Error invoicing fee: {e}")
        flash("Failed to generate fee ledger.", "danger")
        
    return redirect(url_for('fees'))

@app.route('/fees/pay', methods=['POST'])
@role_required('admin')
def admin_record_payment():
    fee_id = request.form.get('fee_id')
    amount_paid_add = float(request.form.get('amount_paid', 0.0))
    receipt_number = request.form.get('receipt_number')
    
    record = query_db("SELECT * FROM fees WHERE id = %s", (fee_id,), one=True)
    if not record:
        flash("Invoice record not found.", "danger")
        return redirect(url_for('fees'))
        
    amount_total = float(record['amount_total'])
    amount_paid_existing = float(record['amount_paid'])
    amount_paid_new = amount_paid_existing + amount_paid_add
    
    status = 'paid' if amount_paid_new >= amount_total else 'partial'
    
    try:
        execute_db(
            "UPDATE fees SET amount_paid = %s, status = %s, payment_date = %s, receipt_number = %s WHERE id = %s",
            (amount_paid_new, status, datetime.now(), receipt_number, fee_id)
        )
        
        stu_email = query_db("SELECT u.email FROM students s JOIN users u ON s.user_id = u.id WHERE s.id = %s", (record['student_id'],), one=True)
        if stu_email:
            send_email_simulation(
                stu_email['email'],
                "Payment Received Receipt",
                f"We received a payment of ${amount_paid_add} for Invoice INV-{fee_id}. Current status: {status.upper()}."
            )
            
        flash("Manual payment successfully posted.", "success")
    except Exception as e:
        logger.error(f"Error posting payment: {e}")
        flash("Failed to post fee payment.", "danger")
        
    return redirect(url_for('fees'))

# ==================== PROFILE & SETTINGS ROUTES ====================

@app.route('/profile')
@login_required
def profile():
    role = session.get('role')
    user_id = session.get('user_id')
    
    profile = {}
    
    if role == 'admin':
        profile = query_db("SELECT * FROM users WHERE id = %s", (user_id,), one=True)
    elif role == 'faculty':
        profile = query_db(
            """
            SELECT f.*, u.username, u.email, d.name as dept_name, u.created_at
            FROM faculty f
            JOIN users u ON f.user_id = u.id
            JOIN departments d ON f.department_id = d.id
            WHERE f.user_id = %s
            """,
            (user_id,),
            one=True
        )
    elif role == 'student':
        profile = query_db(
            """
            SELECT s.*, u.username, u.email, d.name as dept_name, u.created_at
            FROM students s
            JOIN users u ON s.user_id = u.id
            JOIN departments d ON s.department_id = d.id
            WHERE s.user_id = %s
            """,
            (user_id,),
            one=True
        )
        
    # Format date fields
    for field in ['dob', 'admission_date', 'hire_date', 'created_at']:
        if field in profile and profile[field]:
            if isinstance(profile[field], (date, datetime)):
                profile[field] = profile[field].strftime('%Y-%m-%d')
                
    return render_template('profile.html', profile=profile)

@app.route('/profile/update', methods=['POST'])
@login_required
def update_profile():
    role = session.get('role')
    user_id = session.get('user_id')
    phone = request.form.get('phone')
    address = request.form.get('address')
    
    try:
        if role == 'student':
            execute_db("UPDATE students SET phone = %s, address = %s WHERE user_id = %s", (phone, address, user_id))
        elif role == 'faculty':
            execute_db("UPDATE faculty SET phone = %s, address = %s WHERE user_id = %s", (phone, address, user_id))
        
        # Also update user email if allowed (let's keep user details updated)
        flash("Personal contact registry updated.", "success")
    except Exception as e:
        logger.error(f"Error updating profile details: {e}")
        flash("Failed to update profile info.", "danger")
        
    return redirect(url_for('profile'))

@app.route('/profile/upload', methods=['POST'])
@role_required('student')
def upload_photo():
    user_id = session.get('user_id')
    
    if 'photo' not in request.files:
        flash("No photo file provided.", "danger")
        return redirect(url_for('profile'))
        
    file = request.files['photo']
    if file.filename == '':
        flash("No file selected.", "danger")
        return redirect(url_for('profile'))
        
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        # Prepend user ID to make file unique
        unique_filename = f"avatar_{user_id}_{filename}"
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_filename))
        
        try:
            execute_db("UPDATE students SET photo_path = %s WHERE user_id = %s", (unique_filename, user_id))
            flash("Avatar photo uploaded successfully.", "success")
        except Exception as e:
            logger.error(f"Error uploading avatar filename to DB: {e}")
            flash("Failed to link avatar picture.", "danger")
    else:
        flash("Allowed file formats: PNG, JPG, JPEG, GIF.", "warning")
        
    return redirect(url_for('profile'))

@app.route('/settings')
@login_required
def settings():
    return render_template('settings.html')

@app.route('/settings/password', methods=['POST'])
@login_required
def change_password():
    user_id = session.get('user_id')
    current_pw = request.form.get('current_password')
    new_pw = request.form.get('new_password')
    confirm_pw = request.form.get('confirm_password')
    
    if new_pw != confirm_pw:
        flash("Passwords confirmation mismatch.", "danger")
        return redirect(url_for('settings'))
        
    user = query_db("SELECT password_hash FROM users WHERE id = %s", (user_id,), one=True)
    if user and check_password_hash(user['password_hash'], current_pw):
        try:
            pw_hash = generate_password_hash(new_pw)
            execute_db("UPDATE users SET password_hash = %s WHERE id = %s", (pw_hash, user_id))
            flash("Portal password changed successfully.", "success")
        except Exception as e:
            logger.error(f"Error updating password: {e}")
            flash("Database execution error.", "danger")
    else:
        flash("Incorrect current password details.", "danger")
        
    return redirect(url_for('settings'))

@app.route('/settings/preferences', methods=['POST'])
@login_required
def update_preferences():
    email_notif = 'email_notif' in request.form
    session['email_notif'] = email_notif
    flash("Account preferences saved successfully.", "success")
    return redirect(url_for('settings'))

# ==================== REPORTS AND EXPORTS GENERATORS ====================

@app.route('/reports/attendance/pdf')
@role_required('student')
def export_attendance_pdf():
    user_id = session.get('user_id')
    stu = query_db(
        "SELECT s.id, s.first_name, s.last_name, s.roll_number, d.name as dept_name FROM students s JOIN departments d ON s.department_id = d.id WHERE s.user_id = %s",
        (user_id,), one=True
    )
    if not stu:
        return abort(404)
        
    logs = query_db(
        """
        SELECT a.date, a.status, c.code as course_code, c.name as course_name
        FROM attendance a
        JOIN courses c ON a.course_id = c.id
        WHERE a.student_id = %s
        ORDER BY a.date DESC
        """,
        (stu['id'],)
    )
    
    # FPDF2 generation
    pdf = ERPPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    
    pdf.set_fill_color(248, 249, 253)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 8, f"Student: {stu['first_name']} {stu['last_name']} ({stu['roll_number']})", ln=1, fill=True)
    pdf.cell(0, 8, f"Department: {stu['dept_name']}", ln=1, fill=True)
    pdf.ln(8)
    
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 10, "Attendance History Summary Logs", ln=1)
    
    # Table Header
    pdf.set_fill_color(79, 70, 229)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(70, 9, "Course Subject", border=1, fill=True)
    pdf.cell(30, 9, "Code", border=1, fill=True, align="C")
    pdf.cell(40, 9, "Date", border=1, fill=True, align="C")
    pdf.cell(40, 9, "Status", border=1, fill=True, align="C")
    pdf.ln()
    
    # Table Rows
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "", 9)
    fill = False
    for log in logs:
        pdf.set_fill_color(245, 247, 250) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.cell(70, 8, log['course_name'], border=1, fill=True)
        pdf.cell(30, 8, log['course_code'], border=1, fill=True, align="C")
        pdf.cell(40, 8, str(log['date']), border=1, fill=True, align="C")
        pdf.cell(40, 8, log['status'].upper(), border=1, fill=True, align="C")
        pdf.ln()
        fill = not fill
        
    buffer = BytesIO()
    pdf_bytes = pdf.output()
    buffer.write(pdf_bytes)
    buffer.seek(0)
    return send_file(
        buffer, 
        mimetype='application/pdf', 
        as_attachment=True, 
        download_name=f"attendance_report_{stu['roll_number']}.pdf"
    )

@app.route('/reports/marks/pdf')
@role_required('student')
def export_marks_pdf():
    user_id = session.get('user_id')
    stu = query_db(
        "SELECT s.id, s.first_name, s.last_name, s.roll_number, d.name as dept_name FROM students s JOIN departments d ON s.department_id = d.id WHERE s.user_id = %s",
        (user_id,), one=True
    )
    if not stu:
        return abort(404)
        
    marks = query_db(
        """
        SELECT m.*, c.name as course_name, c.code as course_code
        FROM marks m
        JOIN courses c ON m.course_id = c.id
        WHERE m.student_id = %s
        ORDER BY c.code
        """,
        (stu['id'],)
    )
    
    pdf = ERPPDF()
    pdf.alias_nb_pages()
    pdf.add_page()
    
    pdf.set_fill_color(248, 249, 253)
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 8, f"Student: {stu['first_name']} {stu['last_name']} ({stu['roll_number']})", ln=1, fill=True)
    pdf.cell(0, 8, f"Department: {stu['dept_name']}", ln=1, fill=True)
    pdf.ln(8)
    
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 10, "Academic Examination Report Card", ln=1)
    
    # Table Header
    pdf.set_fill_color(14, 165, 233)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(30, 9, "Course Code", border=1, fill=True, align="C")
    pdf.cell(70, 9, "Course Subject", border=1, fill=True)
    pdf.cell(35, 9, "Exam Type", border=1, fill=True, align="C")
    pdf.cell(25, 9, "Score", border=1, fill=True, align="C")
    pdf.cell(20, 9, "Grade", border=1, fill=True, align="C")
    pdf.ln()
    
    # Table Rows
    pdf.set_text_color(15, 23, 42)
    pdf.set_font("Helvetica", "", 9)
    fill = False
    for row in marks:
        pdf.set_fill_color(245, 247, 250) if fill else pdf.set_fill_color(255, 255, 255)
        pdf.cell(30, 8, row['course_code'], border=1, fill=True, align="C")
        pdf.cell(70, 8, row['course_name'], border=1, fill=True)
        pdf.cell(35, 8, row['exam_type'], border=1, fill=True, align="C")
        score_text = f"{row['marks_obtained']}/{row['max_marks']}"
        pdf.cell(25, 8, score_text, border=1, fill=True, align="C")
        pdf.cell(20, 8, row['grade'] or '-', border=1, fill=True, align="C")
        pdf.ln()
        fill = not fill
        
    buffer = BytesIO()
    pdf_bytes = pdf.output()
    buffer.write(pdf_bytes)
    buffer.seek(0)
    return send_file(
        buffer, 
        mimetype='application/pdf', 
        as_attachment=True, 
        download_name=f"report_card_{stu['roll_number']}.pdf"
    )

@app.route('/reports/students/excel')
@role_required('admin')
def export_students_excel():
    role_type = request.args.get('role', 'student')
    search = request.args.get('search', '')
    dept_filter = request.args.get('dept_filter', '')
    
    if role_type == 'student':
        query = """
            SELECT s.roll_number, s.first_name, s.last_name, s.gender, s.dob, s.phone, s.address, d.name as department_name, s.admission_date, u.email
            FROM students s 
            JOIN users u ON s.user_id = u.id 
            JOIN departments d ON s.department_id = d.id
            WHERE 1=1
        """
    else:
        query = """
            SELECT f.employee_id, f.first_name, f.last_name, f.gender, f.dob, f.phone, f.address, f.designation, d.name as department_name, f.hire_date, u.email
            FROM faculty f 
            JOIN users u ON f.user_id = u.id 
            JOIN departments d ON f.department_id = d.id
            WHERE 1=1
        """
        
    params = []
    
    if search:
        if role_type == 'student':
            query += " AND (s.first_name LIKE %s OR s.last_name LIKE %s OR s.roll_number LIKE %s OR u.email LIKE %s)"
        else:
            query += " AND (f.first_name LIKE %s OR f.last_name LIKE %s OR f.employee_id LIKE %s OR u.email LIKE %s)"
        search_wild = f"%{search}%"
        params.extend([search_wild, search_wild, search_wild, search_wild])
        
    if dept_filter:
        if role_type == 'student':
            query += " AND s.department_id = %s"
        else:
            query += " AND f.department_id = %s"
        params.append(dept_filter)
        
    data = query_db(query, params)
    
    # Export to Excel using pandas
    df = pd.DataFrame(data)
    
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name=role_type.capitalize() + 's')
        
    buffer.seek(0)
    return send_file(
        buffer, 
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=f"{role_type}s_directory_export.xlsx"
    )

@app.route('/reports/fees/excel')
@role_required('admin')
def export_fees_excel():
    search = request.args.get('search', '')
    status_filter = request.args.get('status_filter', '')
    
    query = """
        SELECT f.id as invoice_id, s.roll_number, s.first_name, s.last_name, f.amount_total, f.amount_paid, (f.amount_total - f.amount_paid) as balance_due, f.due_date, f.status, f.payment_date, f.receipt_number
        FROM fees f
        JOIN students s ON f.student_id = s.id
        WHERE 1=1
    """
    params = []
    
    if search:
        query += " AND (s.first_name LIKE %s OR s.last_name LIKE %s OR s.roll_number LIKE %s)"
        search_wild = f"%{search}%"
        params.extend([search_wild, search_wild, search_wild])
        
    if status_filter:
        query += " AND f.status = %s"
        params.append(status_filter)
        
    data = query_db(query, params)
    df = pd.DataFrame(data)
    
    # Format date/timestamp fields in pandas
    if not df.empty:
        if 'due_date' in df.columns:
            df['due_date'] = df['due_date'].astype(str)
        if 'payment_date' in df.columns:
            df['payment_date'] = df['payment_date'].astype(str)
            
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='Fee Ledger Collections')
        
    buffer.seek(0)
    return send_file(
        buffer, 
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name="fee_collections_report.xlsx"
    )

# ==================== MAIN SERVER BOOT ====================

if __name__ == '__main__':
    # Initialize the database schema and sample seed records on boot
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    schema_path = os.path.join(BASE_DIR, 'schema.sql')
    
    try:
        logger.info("Initializing system database...")
        init_db(schema_path)
    except Exception as e:
        logger.error(f"Critical Error initializing database on startup: {e}")
        logger.error("Please configure MySQL database user privileges correctly in config.py or .env")
        
    logger.info("Booting Flask web app server...")
    app.run(host='0.0.0.0', port=5000, debug=True)
