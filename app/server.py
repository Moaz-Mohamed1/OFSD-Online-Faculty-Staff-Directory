"""OFSD server: business rules, JSON API (/api/...) and the static front-end (frontend/)."""
import csv, hashlib, io, json, os, re, secrets, sqlite3, threading, time
from datetime import datetime
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.abspath(__file__))
SESSION_SECONDS = 30 * 60
PW = 'Demo@1234'  # demo password for every seeded account
ALL = ('student', 'faculty', 'university_admin', 'system_admin')
FIELDS = ('title', 'specialty', 'office', 'phone', 'public_email', 'bio')
REQUIRED_COLS = ('full_name', 'email', 'college', 'department', 'title')
EMAIL_RX = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')

SCHEMA = """
CREATE TABLE University (university_id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, country TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active');
CREATE TABLE College (college_id INTEGER PRIMARY KEY, university_id INTEGER NOT NULL REFERENCES University, name TEXT NOT NULL, UNIQUE (university_id, name));
CREATE TABLE Department (department_id INTEGER PRIMARY KEY, college_id INTEGER NOT NULL REFERENCES College, name TEXT NOT NULL, UNIQUE (college_id, name));
CREATE TABLE AppUser (user_id INTEGER PRIMARY KEY, university_id INTEGER REFERENCES University, email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active');
CREATE TABLE FacultyMember (faculty_id INTEGER PRIMARY KEY, user_id INTEGER UNIQUE NOT NULL REFERENCES AppUser, department_id INTEGER NOT NULL REFERENCES Department, full_name TEXT NOT NULL, title TEXT, specialty TEXT, office TEXT, phone TEXT, public_email TEXT, bio TEXT, details TEXT NOT NULL DEFAULT '{}', status TEXT NOT NULL DEFAULT 'active');
CREATE TABLE ChangeRequest (request_id INTEGER PRIMARY KEY, faculty_id INTEGER NOT NULL REFERENCES FacultyMember, university_id INTEGER NOT NULL REFERENCES University, new_data TEXT NOT NULL, old_data TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending', submitted_at TEXT NOT NULL, reviewed_by INTEGER REFERENCES AppUser, reviewed_at TEXT, reject_reason TEXT);
CREATE TABLE Notification (notification_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES AppUser, message TEXT NOT NULL, is_read INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE TABLE AuditLog (log_id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES AppUser, action TEXT NOT NULL, target TEXT, created_at TEXT NOT NULL);
"""

class ApiError(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status, self.msg = status, msg

def err(status, msg):
    raise ApiError(status, msg)

def now():
    return datetime.now().isoformat(timespec='seconds')

def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + '$' + hashlib.pbkdf2_hmac('sha256', pw.encode(), salt.encode(), 100_000).hex()

def check_pw(pw, stored):
    return secrets.compare_digest(hash_pw(pw, stored.split('$')[0]), stored)

def text(body, key):
    v = str(body.get(key) or '').strip()
    if not v:
        err(400, f'{key} is required')
    return v

def email_of(v):
    v = str(v or '').strip().lower()
    if not EMAIL_RX.match(v):
        err(400, 'Invalid email')
    return v

ROUTES = []
def route(method, pattern, roles=None):
    def deco(fn):
        ROUTES.append((method, re.compile('^' + pattern + '$'), fn, roles))
        return fn
    return deco

class Database:
    """Singleton: one shared SQLite connection for the whole application."""
    _instance = None
    _guard = threading.Lock()

    def __init__(self, path):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    @classmethod
    def instance(cls, path=':memory:'):
        with cls._guard:
            if cls._instance is None:
                cls._instance = cls(path)
            return cls._instance

    @classmethod
    def reset(cls, path=':memory:'):
        with cls._guard:
            if cls._instance is not None:
                cls._instance.conn.close()
            cls._instance = cls(path)
            return cls._instance

class ChangeRequestSubject:
    """Observer pattern (subject): tells every attached observer about a change-request event."""
    def __init__(self):
        self._observers = []

    def attach(self, observer):
        self._observers.append(observer)

    def notify(self, event, payload):
        for obs in self._observers:
            try:
                obs.update(event, payload)
            except Exception as e:  # one failing observer must not block the save (section 9.9)
                print('observer failed:', e)

class NotificationObserver:
    def __init__(self, app):
        self.app = app

    def update(self, event, payload):
        if event == 'submitted':
            for uid in payload['admin_ids']:
                self.app.notify(uid, f"New change request #{payload['request_id']} from {payload['faculty']}")
        elif event in ('approved', 'rejected'):
            msg = f"Your change request #{payload['request_id']} was {event}"
            if payload.get('reason'):
                msg += f": {payload['reason']}"
            self.app.notify(payload['faculty_user_id'], msg)

class AuditObserver:
    def __init__(self, app):
        self.app = app

    def update(self, event, payload):
        self.app.audit(payload['actor_id'], f'change_request_{event}', f"request {payload['request_id']}")

class OFSD:
    def __init__(self, path=':memory:'):
        self.db = Database.instance(path).conn
        self.sessions, self.lock = {}, threading.RLock()
        self.events = ChangeRequestSubject()
        self.events.attach(NotificationObserver(self))
        self.events.attach(AuditObserver(self))

    def q(self, sql, args=()):
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def q1(self, sql, args=()):
        rows = self.q(sql, args)
        return rows[0] if rows else None

    def run(self, sql, args=()):
        cur = self.db.execute(sql, args)
        self.db.commit()
        return cur.lastrowid

    def audit(self, uid, action, target):
        self.run('INSERT INTO AuditLog(user_id, action, target, created_at) VALUES(?,?,?,?)', (uid, action, target, now()))

    def notify(self, uid, msg):
        self.run('INSERT INTO Notification(user_id, message, created_at) VALUES(?,?,?)', (uid, msg, now()))

    def add_user(self, email, pw, role, uni=None):
        # EmailGateway stub: reset links and first-login emails would be sent here.
        return self.run('INSERT INTO AppUser(university_id, email, password_hash, role) VALUES(?,?,?,?)', (uni, email, hash_pw(pw), role))

    def require(self, token, roles):
        s = self.sessions.get(token) if token else None
        if not s:
            err(401, 'Login required')
        if time.time() - s['last'] > SESSION_SECONDS:
            self.sessions.pop(token, None)
            err(401, 'Session expired after 30 minutes of inactivity')
        s['last'] = time.time()
        u = self.q1('SELECT user_id, university_id, role, status FROM AppUser WHERE user_id = ?', (s['user_id'],))
        if u['status'] != 'active':
            err(403, 'Account is inactive')
        if u['role'] not in roles:
            err(403, 'Your role cannot use this function')
        u['token'] = token
        return u

    def handle(self, method, url, body, token):
        with self.lock:
            try:
                for m, rx, fn, roles in ROUTES:
                    hit = rx.match(url.path)
                    if m == method and hit:
                        user = self.require(token, roles) if roles else None
                        return fn(self, user, parse_qs(url.query), body, *hit.groups())
                return 404, {'error': 'Not found'}
            except ApiError as e:
                return e.status, {'error': e.msg}

# ---- Module 1: search and public profile (public, approved data only)
FAC_SQL = """SELECT f.faculty_id, f.full_name, f.title, f.specialty, f.office, f.phone, f.public_email, f.bio, f.details, f.status,
 d.name AS department, c.name AS college, s.name AS university, s.university_id
 FROM FacultyMember f JOIN Department d ON d.department_id = f.department_id
 JOIN College c ON c.college_id = d.college_id JOIN University s ON s.university_id = c.university_id
 WHERE f.status = 'active' AND s.status = 'active'"""

def public_row(r):
    r = dict(r)
    r.pop('status', None)
    r['details'] = json.loads(r['details'] or '{}')
    return r

@route('GET', r'/api/search')
def search(app, user, qs, body):
    sql, args = FAC_SQL, []
    kw = qs.get('q', [''])[0].strip().lower()
    if kw:
        sql += ' AND (lower(f.full_name) LIKE ? OR lower(f.specialty) LIKE ? OR lower(d.name) LIKE ?)'
        args += [f'%{kw}%'] * 3
    for key, col in (('univ', 's.name'), ('college', 'c.name'), ('dept', 'd.name'), ('spec', 'f.specialty')):
        v = qs.get(key, [''])[0]
        if v:
            sql += f' AND {col} = ?'
            args.append(v)
    return 200, [public_row(r) for r in app.q(sql + ' ORDER BY f.full_name', args)]

@route('GET', r'/api/faculty/(\d+)')
def profile(app, user, qs, body, fid):
    row = app.q1(FAC_SQL + ' AND f.faculty_id = ?', (int(fid),))
    if not row:
        err(404, 'Profile not available')
    return 200, public_row(row)

# ---- Module 2: login, logout, session (30 minutes)
@route('POST', r'/api/login')
def login(app, user, qs, body):
    row = app.q1('SELECT * FROM AppUser WHERE email = ?', (str(body.get('email', '')).strip().lower(),))
    if not row or not check_pw(str(body.get('password', '')), row['password_hash']):
        err(401, 'Wrong email or password')
    if row['status'] != 'active':
        err(403, 'Account is inactive')
    token = secrets.token_urlsafe(24)
    app.sessions[token] = {'user_id': row['user_id'], 'last': time.time()}
    return 200, {'token': token, 'role': row['role']}

@route('POST', r'/api/logout', roles=ALL)
def logout(app, user, qs, body):
    app.sessions.pop(user['token'], None)
    return 200, {'ok': True}

@route('GET', r'/api/notifications', roles=('faculty', 'university_admin'))
def notifications(app, user, qs, body):
    return 200, app.q('SELECT notification_id, message, is_read, created_at FROM Notification WHERE user_id = ? ORDER BY notification_id DESC', (user['user_id'],))

# ---- Module 3: profile change requests and approval (maker-checker)
def clean_details(body):
    hours = body.get('office_hours') or []
    for h in hours:
        if not (h.get('day') and h.get('start') and h.get('end')):
            err(400, 'Office hour needs day, start and end')
        if h['end'] <= h['start']:
            err(400, 'End time must be after start time')
    for a in hours:
        for b in hours:
            if a is not b and a['day'] == b['day'] and a['start'] < b['end'] and b['start'] < a['end']:
                err(400, 'Office hours overlap')
    return {'office_hours': hours, 'courses': body.get('courses') or [], 'research': body.get('research') or []}

@route('GET', r'/api/profile', roles=('faculty',))
def get_my_profile(app, user, qs, body):
    fac = app.q1('SELECT * FROM FacultyMember WHERE user_id = ?', (user['user_id'],))
    if not fac:
        err(404, 'Faculty profile not found')
    return 200, public_row(fac)

@route('POST', r'/api/profile', roles=('faculty',))
def submit_change(app, user, qs, body):
    fac = app.q1('SELECT * FROM FacultyMember WHERE user_id = ?', (user['user_id'],))
    if not fac:
        err(404, 'Faculty profile not found')
    new = {k: str(body.get(k) or '').strip() for k in FIELDS}
    if new['public_email'] and not EMAIL_RX.match(new['public_email']):
        err(400, 'Invalid public email')
    new['details'] = clean_details(body)
    old = {k: fac[k] or '' for k in FIELDS}
    old['details'] = json.loads(fac['details'] or '{}')
    rid = app.run('INSERT INTO ChangeRequest(faculty_id, university_id, new_data, old_data, status, submitted_at) VALUES(?,?,?,?,?,?)',
                  (fac['faculty_id'], user['university_id'], json.dumps(new), json.dumps(old), 'pending', now()))
    admins = [a['user_id'] for a in app.q("SELECT user_id FROM AppUser WHERE role = 'university_admin' AND university_id = ?", (user['university_id'],))]
    app.events.notify('submitted', {'request_id': rid, 'faculty': fac['full_name'], 'admin_ids': admins, 'actor_id': user['user_id']})
    return 201, {'request_id': rid, 'status': 'pending'}

@route('GET', r'/api/requests', roles=('university_admin',))
def list_requests(app, user, qs, body):
    rows = app.q("""SELECT r.request_id, r.status, r.submitted_at, r.old_data, r.new_data, f.full_name
                    FROM ChangeRequest r JOIN FacultyMember f ON f.faculty_id = r.faculty_id
                    WHERE r.university_id = ? AND r.status = 'pending' ORDER BY r.request_id""", (user['university_id'],))
    for r in rows:
        r['old_data'] = json.loads(r['old_data'])
        r['new_data'] = json.loads(r['new_data'])
    return 200, rows

@route('POST', r'/api/requests/(\d+)/decision', roles=('university_admin',))
def decide(app, user, qs, body, rid):
    r = app.q1('SELECT * FROM ChangeRequest WHERE request_id = ?', (int(rid),))
    if not r:
        err(404, 'Request not found')
    if r['university_id'] != user['university_id']:
        err(403, 'This request belongs to another university')
    if r['status'] != 'pending':
        err(409, 'Request was already decided')
    decision, reason = body.get('decision'), None
    if decision == 'approve':
        new = json.loads(r['new_data'])
        details = new.pop('details')
        app.run(f"UPDATE FacultyMember SET {', '.join(k + ' = ?' for k in FIELDS)}, details = ? WHERE faculty_id = ?",
                [new[k] for k in FIELDS] + [json.dumps(details), r['faculty_id']])
        status = 'approved'
    elif decision == 'reject':
        reason = str(body.get('reason') or '').strip()
        if not reason:
            err(400, 'A reason is required to reject')
        status = 'rejected'
    else:
        err(400, "decision must be 'approve' or 'reject'")
    app.run('UPDATE ChangeRequest SET status = ?, reviewed_by = ?, reviewed_at = ?, reject_reason = ? WHERE request_id = ?',
            (status, user['user_id'], now(), reason, r['request_id']))
    fac_user = app.q1('SELECT user_id FROM FacultyMember WHERE faculty_id = ?', (r['faculty_id'],))['user_id']
    app.events.notify(status, {'request_id': r['request_id'], 'faculty_user_id': fac_user, 'reason': reason, 'actor_id': user['user_id']})
    return 200, {'status': status}

# ---- Module 4: university administration (always limited to the admin's university)
@route('POST', r'/api/colleges', roles=('university_admin',))
def add_college(app, user, qs, body):
    name = text(body, 'name')
    if app.q1('SELECT 1 FROM College WHERE university_id = ? AND name = ?', (user['university_id'], name)):
        err(409, 'A college with this name already exists')
    cid = app.run('INSERT INTO College(university_id, name) VALUES(?, ?)', (user['university_id'], name))
    app.audit(user['user_id'], 'add_college', name)
    return 201, {'college_id': cid, 'name': name}

@route('POST', r'/api/departments', roles=('university_admin',))
def add_department(app, user, qs, body):
    name = text(body, 'name')
    college = app.q1('SELECT * FROM College WHERE college_id = ? AND university_id = ?', (body.get('college_id'), user['university_id']))
    if not college:
        err(404, 'College not found in your university')
    if app.q1('SELECT 1 FROM Department WHERE college_id = ? AND name = ?', (college['college_id'], name)):
        err(409, 'A department with this name already exists in this college')
    did = app.run('INSERT INTO Department(college_id, name) VALUES(?, ?)', (college['college_id'], name))
    app.audit(user['user_id'], 'add_department', name)
    return 201, {'department_id': did, 'name': name}

@route('GET', r'/api/staff', roles=('university_admin',))
def list_staff(app, user, qs, body):
    return 200, app.q("""SELECT f.faculty_id, f.full_name, f.title, f.status, u.email, d.name AS department, c.name AS college
                         FROM FacultyMember f JOIN AppUser u ON u.user_id = f.user_id
                         JOIN Department d ON d.department_id = f.department_id
                         JOIN College c ON c.college_id = d.college_id
                         WHERE c.university_id = ? ORDER BY f.faculty_id""", (user['university_id'],))

@route('POST', r'/api/import', roles=('university_admin',))
def import_staff(app, user, qs, body):
    reader = csv.DictReader(io.StringIO(str(body.get('csv') or '')))
    if not reader.fieldnames or any(c not in reader.fieldnames for c in REQUIRED_COLS):
        err(400, 'File must be CSV with columns: ' + ', '.join(REQUIRED_COLS))
    imported, skipped = 0, []
    for n, row in enumerate(reader, start=2):
        try:
            email = email_of(row.get('email'))
            name = (row.get('full_name') or '').strip()
            if not name:
                raise ApiError(400, 'Missing full name')
            if app.q1('SELECT 1 FROM AppUser WHERE email = ?', (email,)):
                raise ApiError(409, 'Duplicate email')
            dept = app.q1("""SELECT d.department_id FROM Department d JOIN College c ON c.college_id = d.college_id
                             WHERE c.university_id = ? AND c.name = ? AND d.name = ?""",
                          (user['university_id'], (row.get('college') or '').strip(), (row.get('department') or '').strip()))
            if not dept:
                raise ApiError(400, 'Unknown college or department')
            uid = app.add_user(email, secrets.token_urlsafe(12), 'faculty', user['university_id'])
            app.run('INSERT INTO FacultyMember(user_id, department_id, full_name, title, details) VALUES(?,?,?,?,?)',
                    (uid, dept['department_id'], name, (row.get('title') or '').strip(), '{}'))
            imported += 1
        except ApiError as e:
            skipped.append({'row': n, 'reason': e.msg})
    app.audit(user['user_id'], 'import_staff', f'{imported} rows')
    return 200, {'imported': imported, 'skipped': skipped}

# ---- Module 5: platform administration (System Admin only)
@route('POST', r'/api/universities', roles=('system_admin',))
def add_university(app, user, qs, body):
    name, country = text(body, 'name'), text(body, 'country')
    if app.q1('SELECT 1 FROM University WHERE name = ?', (name,)):
        err(409, 'A university with this name already exists')
    uid = app.run('INSERT INTO University(name, country) VALUES(?, ?)', (name, country))
    app.audit(user['user_id'], 'add_university', name)
    return 201, {'university_id': uid, 'name': name}

@route('POST', r'/api/universities/(\d+)/status', roles=('system_admin',))
def set_university_status(app, user, qs, body, uid):
    status = body.get('status')
    if status not in ('active', 'inactive'):
        err(400, "status must be 'active' or 'inactive'")
    if not app.q1('SELECT 1 FROM University WHERE university_id = ?', (int(uid),)):
        err(404, 'University not found')
    app.run('UPDATE University SET status = ? WHERE university_id = ?', (status, int(uid)))
    app.audit(user['user_id'], 'set_university_status', f'{uid} {status}')
    return 200, {'university_id': int(uid), 'status': status}

@route('POST', r'/api/admins', roles=('system_admin',))
def create_admin(app, user, qs, body):
    email = email_of(body.get('email'))
    uni = body.get('university_id')
    if not app.q1('SELECT 1 FROM University WHERE university_id = ?', (uni,)):
        err(404, 'University not found')
    if app.q1('SELECT 1 FROM AppUser WHERE email = ?', (email,)):
        err(409, 'This email is already used')
    uid = app.add_user(email, secrets.token_urlsafe(12), 'university_admin', uni)
    app.audit(user['user_id'], 'create_university_admin', email)
    return 201, {'user_id': uid, 'email': email, 'university_id': uni}

@route('GET', r'/api/stats', roles=('system_admin',))
def stats(app, user, qs, body):
    return 200, app.q("""SELECT u.university_id, u.name, u.country, u.status,
      (SELECT COUNT(*) FROM College c WHERE c.university_id = u.university_id) AS colleges,
      (SELECT COUNT(*) FROM Department d JOIN College c ON c.college_id = d.college_id WHERE c.university_id = u.university_id) AS departments,
      (SELECT COUNT(*) FROM FacultyMember f JOIN Department d ON d.department_id = f.department_id JOIN College c ON c.college_id = d.college_id WHERE c.university_id = u.university_id) AS faculty,
      (SELECT COUNT(*) FROM ChangeRequest r WHERE r.university_id = u.university_id AND r.status = 'pending') AS pending,
      (SELECT COUNT(*) FROM ChangeRequest r WHERE r.university_id = u.university_id AND r.status = 'approved') AS approved,
      (SELECT COUNT(*) FROM ChangeRequest r WHERE r.university_id = u.university_id AND r.status = 'rejected') AS rejected
      FROM University u ORDER BY u.name""")

def seed(app):
    app.run("INSERT INTO University(name, country) VALUES('Cairo University', 'Egypt'), ('Alexandria University', 'Egypt')")
    app.run("INSERT INTO College(university_id, name) VALUES(1, 'Engineering'), (1, 'Business'), (2, 'Engineering')")
    app.run("INSERT INTO Department(college_id, name) VALUES(1, 'Computer Science'), (1, 'Electrical Engineering'), (2, 'Business Administration'), (3, 'Electrical Engineering')")
    app.add_user('sysadmin@ofsd.edu', PW, 'system_admin')
    app.add_user('admin@cu.edu.eg', PW, 'university_admin', 1)
    app.add_user('admin@alex.edu.eg', PW, 'university_admin', 2)
    sara = app.add_user('sara.ahmed@cu.edu.eg', PW, 'faculty', 1)
    omar = app.add_user('omar.hassan@alex.edu.eg', PW, 'faculty', 2)
    details = {'office_hours': [{'day': 'Sunday', 'start': '10:00', 'end': '12:00'}],
               'courses': [{'code': 'CS401', 'name': 'Machine Learning'}],
               'research': [{'title': 'Deep learning for Arabic OCR', 'year': 2024}]}
    app.run('INSERT INTO FacultyMember(user_id, department_id, full_name, title, specialty, office, phone, public_email, bio, details) VALUES(?,?,?,?,?,?,?,?,?,?)',
            (sara, 1, 'Dr. Sara Ahmed', 'Associate Professor', 'Machine Learning', 'B-204', '+20 2 1234 5678', 'sara.ahmed@cu.edu.eg', 'Researcher in machine learning.', json.dumps(details)))
    app.run('INSERT INTO FacultyMember(user_id, department_id, full_name, title, specialty, office, phone, public_email, bio, details) VALUES(?,?,?,?,?,?,?,?,?,?)',
            (omar, 4, 'Dr. Omar Hassan', 'Assistant Professor', 'Power Systems', 'C-110', '+20 3 555 0101', 'omar.hassan@alex.edu.eg', '', '{}'))

def make_app(path=':memory:'):
    Database.reset(path)
    app = OFSD(path)
    seed(app)
    return app

class Handler(SimpleHTTPRequestHandler):
    app = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=os.path.join(ROOT, 'frontend'), **kwargs)

    def log_message(self, *args):
        pass

    def send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def api(self, method):
        n = int(self.headers.get('Content-Length') or 0)
        try:
            body = json.loads(self.rfile.read(n)) if n else {}
        except ValueError:
            return self.send_json(400, {'error': 'Body must be valid JSON'})
        if not isinstance(body, dict):
            body = {}
        auth = self.headers.get('Authorization', '')
        token = auth[7:] if auth.startswith('Bearer ') else None
        status, payload = self.app.handle(method, urlparse(self.path), body, token)
        self.send_json(status, payload)

    def do_GET(self):
        if self.path.startswith('/api/'):
            self.api('GET')
        else:
            super().do_GET()

    def do_POST(self):
        self.api('POST')

def main(port=8000):
    Handler.app = make_app()
    print(f'OFSD running at http://127.0.0.1:{port}  (demo password: {PW})')
    ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()

if __name__ == '__main__':
    main()
