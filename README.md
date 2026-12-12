# OFSD — Online Faculty Staff Directory

A full-stack Software Engineering project implementing an **Online Faculty Staff Directory (OFSD)** across multiple universities with **Role-Based Access Control (RBAC)**, a **Maker-Checker approval workflow**, **CSV staff bulk import**, **bilingual Arabic/English (RTL/LTR) responsive UI**, **26 automated unit tests**, and complete **IEEE SRS & UML documentation**.

---

## Key Features & 5 Modules

| Module | Role | Capabilities |
|---|---|---|
| **M1 · Public Search & Profile** | Public / Students | Live keyword search & filtering by university, college, department, and specialty; displays **only approved** public faculty profiles, office hours, courses, and research. |
| **M2 · Authentication & Session** | All Roles | Salted PBKDF2-SHA256 password hashing, token authentication, role-based redirects, logout, and automatic 30-minute inactivity session timeout. |
| **M3 · Faculty Profile & Maker-Checker Review** | Faculty & University Admin | Faculty edit office/contact info, office hours (with overlap validation), courses, and research. Submissions stay `Pending` without altering public data until reviewed (approved or rejected with a mandatory reason) by their University Admin. |
| **M4 · University Administration & CSV Import** | University Admin | Manage colleges and departments (university-scoped uniqueness), list staff, and bulk-import faculty via CSV with row-by-row validation and skipped-row reporting. |
| **M5 · System Administration** | System Admin | Add/activate/deactivate universities (deactivated universities are hidden from public search), create university admin accounts, and view platform-wide usage statistics. |
| **Non-Functional · Bilingual RTL/LTR & Responsive UI** | All Users | 13 responsive Bootstrap 5 pages with instant Arabic (`RTL`) / English (`LTR`) switching. |

---

## Architecture & Design Patterns

OFSD follows an **MVC-inspired layered architecture** with two GoF design patterns implemented in [`app/server.py`](app/server.py) and documented in [`app/DESIGN_PATTERNS.md`](app/DESIGN_PATTERNS.md):

1. **Singleton Pattern (`Database`)** — Ensures one shared, thread-safe SQLite connection across the application (`Database.instance()`).
2. **Observer Pattern (`ChangeRequestSubject`)** — Decouples change-request workflow events (`submitted`, `approved`, `rejected`) from side effects via `NotificationObserver` and `AuditObserver`.

```mermaid
classDiagram
    class Database {
        -_instance$
        +conn
        +instance(path)$ Database
        +reset(path)$ Database
    }
    class OFSD {
        +db
        +events
        +sessions
        +handle(method, url, body, token)
    }
    class ChangeRequestSubject {
        -_observers
        +attach(observer)
        +notify(event, payload)
    }
    class Observer {
        <<interface>>
        +update(event, payload)
    }
    class NotificationObserver {
        +update(event, payload)
    }
    class AuditObserver {
        +update(event, payload)
    }
    OFSD ..> Database : uses singleton
    OFSD *-- ChangeRequestSubject
    ChangeRequestSubject o-- Observer
    Observer <|.. NotificationObserver
    Observer <|.. AuditObserver
```

### Additional UML Diagrams

| Object Diagram | Communication Diagram |
|---|---|
| ![OFSD Object Diagram](docs/object_diagram.png) | ![OFSD Communication Diagram](docs/communication_diagram.png) |

---

## Tech Stack

- **Backend:** Python 3 (`http.server`, `sqlite3`, `hashlib` PBKDF2-HMAC-SHA256, `csv`) — zero external dependencies required
- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Bootstrap 5.3 (LTR & RTL), Noto Sans Arabic
- **Testing:** Python `unittest` (26 automated test cases) + 10 live manual UI test cases (`TC-01`–`TC-10`)

---

## Quick Start

### 1. Run the Server

```bash
cd app
python server.py
```

Then open **http://127.0.0.1:8000** in your browser.

### 2. Demo Accounts

All seeded demo accounts use the password **`Demo@1234`**:

| Role | Email | Scope |
|---|---|---|
| System Admin | `sysadmin@ofsd.edu` | Platform-wide |
| University Admin | `admin@cu.edu.eg` | Cairo University |
| University Admin | `admin@alex.edu.eg` | Alexandria University |
| Faculty Member | `sara.ahmed@cu.edu.eg` | Cairo University (Computer Science) |
| Faculty Member | `omar.hassan@alex.edu.eg` | Alexandria University (Electrical Engineering) |

### 3. Run the Automated Test Suite

```bash
cd app
python test_ofsd.py
```

Expected result: **`Ran 26 tests ... OK` (26/26 passed)** — generates [`app/TEST_CASES.md`](app/TEST_CASES.md).

---

## Testing & Video Walkthrough

- **Automated Test Cases (26/26 Pass):** [`app/TEST_CASES.md`](app/TEST_CASES.md)
- **Manual UI Test Cases (`TC-01`–`TC-10`, 10/10 Pass):** [`docs/MANUAL_TEST_CASES.md`](docs/MANUAL_TEST_CASES.md)
- **Sample CSV for `TC-08`:** [`app/new_faculty.csv`](app/new_faculty.csv)
- **Recorded Live Test Video (1080p MP4):** [`demo/OFSD_Test_Cases_Video.mp4`](demo/OFSD_Test_Cases_Video.mp4)

---

## Documentation (`docs/`)

- [`OFSD_SRS_Phase1_16UseCases_ActivityDiagrams.docx`](docs/OFSD_SRS_Phase1_16UseCases_ActivityDiagrams.docx) — IEEE SRS Document (Functional/Non-Functional Requirements, 16 Use Cases, Activity Diagrams, ERD)
- [`OFSD_Sequence_Diagrams_Section8.docx`](docs/OFSD_Sequence_Diagrams_Section8.docx) — System Sequence Diagrams (SSDs) & Detailed Sequence Diagrams
- [`OFSD_System_Architecture_Section9.docx`](docs/OFSD_System_Architecture_Section9.docx) — System Architecture & Architectural Patterns
- [`OFSD_Implementation_Class_Diagram_MVC_Section10.docx`](docs/OFSD_Implementation_Class_Diagram_MVC_Section10.docx) — Implementation Class Diagram (MVC Pattern)
- [`OFSD_UML_Diagrams.docx`](docs/OFSD_UML_Diagrams.docx) — Additional UML Diagrams (Object & Communication Diagrams)
- [`MANUAL_TEST_CASES.md`](docs/MANUAL_TEST_CASES.md) — Manual UI Test Cases Report (`TC-01`–`TC-10`)

---

## Project Structure

```text
OFSD-Online-Faculty-Staff-Directory/
├── README.md
├── .gitignore
├── app/
│   ├── server.py               # REST API, business rules, SQLite DB, Singleton & Observer
│   ├── test_ofsd.py            # 26 automated unit & integration tests
│   ├── new_faculty.csv         # Sample CSV for staff import testing (TC-08)
│   ├── DESIGN_PATTERNS.md      # Singleton & Observer documentation + Mermaid UML
│   ├── TEST_CASES.md           # Automated test report (26/26 passed)
│   └── frontend/
│       ├── index.html
│       ├── assets/
│       │   ├── css/style.css
│       │   └── js/app.js
│       └── pages/
│           ├── public/         # search.html, profile.html
│           ├── auth/           # login.html, forgot-password.html, reset-password.html
│           ├── faculty/        # profile-editor.html, notifications.html
│           ├── university-admin/ # review.html, manage.html, staff.html
│           └── system-admin/   # universities.html, admin-account.html, statistics.html
├── docs/                       # SRS, Sequence, Architecture, MVC Class, UML diagrams & test report
└── demo/
    └── OFSD_Test_Cases_Video.mp4
```
