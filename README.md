# College ERP System

A complete, production-quality, and visually stunning College ERP System built using **Python (Flask)**, **MySQL**, **HTML5**, **CSS3**, **JavaScript**, and **Bootstrap 5**.

---

## 🌟 Key Features

### 🔐 Authentication & RBAC (Role-Based Access Control)
- **Role-based routing security** for three distinct roles: Admins, Faculty, and Students.
- **Secure password hashing** using Werkzeug cryptography security.
- Persistent session state monitoring and dark theme caching in browser storage.

### 🛡️ Admin Module
- **Metrics Dashboard**: Quick statistics indicators on student registers, faculty recruitment counts, department catalogs, and fee collections.
- **Analytics Visualizer**: Graphical chart displaying student density per department using Chart.js.
- **Directory Manager**: Modals to perform complete CRUD operations (Create, Read, Update, Delete) on Students and Faculty member registries.
- **Academic Framework Manager**: Operations to manage departments and courses.
- **Lecture Scheduler**: Conflict-check calendar timetable slot manager (preventing room double-bookings and instructor overlaps).
- **Fee Auditor**: Automated invoice bill generator and payment receipt ledger logger.
- **Notices Broadcaster**: Publish system announcements dynamically filtered by target role.

### 👨‍🏫 Faculty Module
- **Attendance Registry**: Select course schedules and dates to check off daily student rosters (Present/Absent/Late).
- **Grades Auditor**: Post marks and assessment grades with automated letter grade calculation.
- **Class Schedules**: Detailed personal weekly lecture list, displaying classrooms and timings.

### 🎓 Student Module
- **Summary Indicators**: Visual attendance gauges (alerting when attendance falls below 75% thresholds).
- **Scorecards**: Overview of individual assignment and examination grades.
- **Schedule**: View the weekly department timetable.
- **Invoices**: Review pending tuition dues and historical transaction receipt reference keys.
- **Profile Customizer**: Update personal contacts and upload custom profile pictures.

### 📊 Report Exports & Printing
- **Excel Exports**: Streaming download of student details, faculty profiles, and collections ledgers using Pandas and OpenPyXL.
- **PDF Report Cards**: Automated printing of professional grade scorecards and attendance logs using FPDF2.
- **Transactional Logs**: Server-side output simulating email receipts for notifications.

---

## 📂 Folder Structure

```text
college-erp-system/
│── app.py             # Main Flask application controllers & routes
│── config.py          # Project configuration, file uploads & limit declarations
│── db.py              # MySQL connection pooling wrapper & database seeder
│── requirements.txt   # Declared external Python libraries
│── schema.sql         # Normalized relational tables & indexes
│── .env               # Environment credentials file (local configurations)
│── README.md          # Complete guide & project index
│
├── static/
│   ├── css/
│   │   └── style.css  # Variables-based theme styles & layout animations
│   ├── js/
│   │   └── main.js   # Theme toggling & form validations script
│   └── images/
│
├── templates/
│   ├── base.html      # Responsive layout shell with sidebar controls
│   ├── index.html     # Portal landing page
│   ├── login.html     # Cryptographic unified login page
│   ├── register.html  # Roster request form (Student/Faculty fields selector)
│   ├── dashboard.html # Role-based workspace dashboards (Chart.js integrations)
│   ├── students.html  # Admin Student directory panel
│   ├── faculty.html   # Admin Faculty directory panel
│   ├── courses.html   # Admin Departments & Courses control sheet
│   ├── attendance.html# Faculty roster marking list / Student logs
│   ├── marks.html     # Faculty grading console / Student scorecard
│   ├── timetable.html # Schedule grids and slots creator
│   ├── fees.html      # Invoices list and payments ledger
│   ├── profile.html   # Editable profiles & profile image uploader
│   └── settings.html  # Password resets & preference variables panel
│
└── uploads/           # Student avatar photo uploads destination (linked dynamically)
```

---

## 🔑 Default Test Accounts (Pre-Seeded)

The system automatically initializes and seeds standard accounts on first launch:

| Role | Username | Password | Details |
| :--- | :--- | :--- | :--- |
| **System Admin** | `admin` | `admin123` | Full access permissions |
| **Faculty Member (CS)** | `faculty1` | `faculty123` | Prof. John Doe (Computer Science) |
| **Faculty Member (ME)** | `faculty2` | `faculty222` | Prof. Jane Smith (Mechanical Eng.) |
| **CS Student** | `student1` | `student123` | Alice Green (CSE Dept - Year 2) |
| **ME Student** | `student2` | `student222` | Bob Brown (Mech Dept - Year 2) |

---

## 🛠️ Installation & Launch

### Prerequisites
1. **Python 3.10+** installed locally.
2. **MySQL Server** installed and running on your machine (listening on port 3306).

### Step-by-Step Setup

1. **Clone or Copy the Project Workspace**
   Navigate to the directory containing the code files:
   ```bash
   cd "c:\Users\pc\OneDrive\college ERP system"
   ```

2. **Create a Virtual Environment (Optional but Recommended)**
   ```bash
   python -m venv venv
   # Activate on Windows:
   venv\Scripts\activate
   ```

3. **Install Dependencies**
   Run pip to install the required modules:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure MySQL Credentials**
   Open the `.env` file in the root directory and update your local MySQL connection settings:
   ```env
   MYSQL_HOST=localhost
   MYSQL_PORT=3306
   MYSQL_USER=root
   MYSQL_PASSWORD=your_local_mysql_password_here
   MYSQL_DB=college_erp
   ```

5. **Run the Application**
   Start the local Flask development server:
   ```bash
   python app.py
   ```
   On launch, the system will automatically:
   - Verify connection parameters.
   - Initialize the `college_erp` database if it does not exist.
   - Parse `schema.sql` to generate all tables and indexes.
   - Seed default test accounts (listed above), timetable schedules, attendance registries, fee bills, and grades history.

6. **Access the Portal**
   Open your browser and navigate to:
   ```text
   http://localhost:5000
   ```

---

## 🛡️ Security Implementations
- **SQL Injection Prevention**: All queries in `db.py` and `app.py` use parameterized DB-API queries (`%s` placeholders). Raw string interpolations in query executions are completely avoided.
- **XSS Protections**: Jinja2 default context auto-escaping handles rendering inputs in HTML tags.
- **Secure Authentication**: Hashing via Werkzeug scrypt/pbkdf2 security hashes.
- **File Upload Isolation**: `werkzeug.utils.secure_filename` strips malicious path symbols, files are restricted to allowed extensions (`.png`, `.jpg`, `.jpeg`, `.gif`), and size limits (2MB) are enforced.

---

## ⚡ Technical Stack Highlights
- **Backend Framework**: Flask (Python) with thread-safe Connection Pooling.
- **Database Engine**: MySQL.
- **PDF Generation Engine**: FPDF2 (pure Python, high-performance report generator).
- **Excel Spreadsheet Export**: Pandas & OpenPyXL.
- **Visual Analytics Charts**: Chart.js integration via CDN.
- **Frontend Theme UI**: Vanilla CSS variables supporting Light / Dark mode matching browser preferences. Icons via Font Awesome. Layout helpers via Bootstrap 5.
