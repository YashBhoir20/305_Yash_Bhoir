from flask import Flask, render_template_string, request, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import random
import time
import smtplib
from email.message import EmailMessage
import json

# ---------- CONFIG ----------
app = Flask(__name__)
# IMPORTANT: Change this key in a production environment
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///evoting.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# NOTE ON EMAIL: This requires configuring "App Passwords" in your Google account
SENDER_EMAIL = "menon.sagar28@gmail.com"
SENDER_PASSWORD = "nihv lzvf hxsa xhom"   # Replace with real app password
# ----------------------------

# ---------- MODELS ----------
class Voter(db.Model):
    """Represents a registered voter."""
    id = db.Column(db.Integer, primary_key=True)
    voter_id = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    has_voted = db.Column(db.Boolean, default=False)
    otp = db.Column(db.String(6), nullable=True)
    otp_expiry = db.Column(db.Float, nullable=True) # Timestamp for expiry

class Candidate(db.Model):
    """Represents an election candidate."""
    id = db.Column(db.Integer, primary_key=True) # This is the Candidate ID
    name = db.Column(db.String(100), nullable=False)
    position = db.Column(db.String(100), nullable=False)
    photo_url = db.Column(db.String(255), nullable=True) # Now holds the Base64 SVG
    votes = db.Column(db.Integer, default=0)

class Admin(db.Model):
    """Represents an administrator for the system."""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)

    def set_password(self, password):
        """Hashes the password for secure storage."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Checks the provided password against the hash."""
        return check_password_hash(self.password_hash, password)
# ----------------------------

# ---------- UTIL (Email setup remains the same) ----------
def generate_otp():
    """Generates a 6-digit one-time password."""
    return str(random.randint(100000, 999999))

def generate_random_voter_id():
    """Generates a unique 8-digit voter ID."""
    return str(random.randint(10000000, 99999999))

def send_otp_email(recipient_email, otp):
    """Sends the OTP via email using SMTP."""
    try:
        msg = EmailMessage()
        msg.set_content(f"Your OTP for voting is: {otp}\nThis code is valid for 5 minutes.")
        msg['Subject'] = 'Your E-Voting OTP Code'
        msg['From'] = SENDER_EMAIL
        msg['To'] = recipient_email

        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as smtp:
            smtp.login(SENDER_EMAIL, SENDER_PASSWORD)
            smtp.send_message(msg)

        print(f"✅ OTP '{otp}' sent to {recipient_email}")
        return True
    except Exception as e:
        print(f"❌ Failed to send OTP email: {e}")
        return False
# ----------------------------

# ---------------------- HTML Templates ----------------------

# Custom CSS for the "animated" logo effect and making it look like an object
CUSTOM_STYLES = """
<style>
    @keyframes pulse-shadow {
        0% { box-shadow: 0 0 0 0 rgba(40, 167, 69, 0.4); }
        70% { box-shadow: 0 0 0 15px rgba(40, 167, 69, 0); }
        100% { box-shadow: 0 0 0 0 rgba(40, 167, 69, 0); }
    }
    .animated-logo {
        /* Apply subtle 3D-like perspective or object styling */
        transform: perspective(1px) translateZ(0); 
        transition: transform 0.3s ease-out;
        
        /* The pulse animation */
        animation: pulse-shadow 2s infinite;
        border: 4px solid #28a745;
        
        /* Ensures the background for the SVG is a nice circular pad */
        background-color: #e9ecef;
        padding: 10px; 
    }
    .animated-logo:hover {
        transform: scale(1.05); /* Slight lift on hover */
    }
</style>
"""

BASE_TEMPLATE = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>E-Voting System</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css" rel="stylesheet">
    {CUSTOM_STYLES}
</head>
<body class="bg-light">
<nav class="navbar navbar-expand-lg navbar-dark bg-dark p-3 shadow-sm">
    <div class="container-fluid">
        <a class="navbar-brand fw-bold" href="/">E-Voting Secure</a>
        <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
            <span class="navbar-toggler-icon"></span>
        </button>
        <div class="collapse navbar-collapse" id="navbarNav">
            <ul class="navbar-nav ms-auto">
                <li class="nav-item">
                    <a class="nav-link" href="{{{{ url_for('login') }}}}">Voter Login</a>
                </li>
                <li class="nav-item">
                    <a class="nav-link" href="{{{{ url_for('admin_login') }}}}">Admin Login</a>
                </li>
                <li class="nav-item">
                    <a class="nav-link btn btn-sm btn-outline-light ms-2" href="{{{{ url_for('results') }}}}">Results</a>
                </li>
            </ul>
        </div>
    </div>
</nav>
<div class="container mt-5">
    {{% block content %}}{{% endblock %}}
</div>
<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>
"""

LOGIN_HTML = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
<div class="row justify-content-center">
    <div class="col-md-6 col-lg-4">
        <div class="card shadow-lg border-0">
            <div class="card-body p-5">
                <h2 class="card-title text-center mb-4 fw-bold">Voter Login</h2>
                <p class="text-center text-muted mb-4">Enter your email to receive a secure One-Time Password (OTP).</p>
                {% if error %}
                <div class="alert alert-danger">{{ error }}</div>
                {% endif %}
                <form method="POST">
                    <div class="mb-3">
                        <label for="email" class="form-label">Email Address</label>
                        <input type="email" name="email" id="email" class="form-control form-control-lg" placeholder="your.email@example.com" required>
                    </div>
                    <button type="submit" class="btn btn-dark w-100 btn-lg mt-3">Send OTP</button>
                </form>
            </div>
        </div>
    </div>
</div>
""")

OTP_HTML = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
<div class="row justify-content-center">
    <div class="col-md-6 col-lg-4">
        <div class="card shadow-lg border-0">
            <div class="card-body p-5">
                <h2 class="card-title text-center mb-4 fw-bold">Verify OTP</h2>
                <p class="text-center text-muted mb-4">A 6-digit code has been sent to your email. It expires in 5 minutes.</p>
                {% if error %}
                <div class="alert alert-danger">{{ error }}</div>
                {% endif %}
                <form method="POST">
                    <div class="mb-3">
                        <label for="otp" class="form-label">OTP Code</label>
                        <input type="text" name="otp" id="otp" class="form-control form-control-lg text-center" placeholder="e.g. 123456" maxlength="6" required>
                    </div>
                    <button type="submit" class="btn btn-success w-100 btn-lg mt-3">Verify & Vote</button>
                </form>
            </div>
        </div>
    </div>
</div>
""")

INDEX_HTML = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
<h2 class="text-center mb-5 fw-bold">Cast Your Vote</h2>
{% if has_voted %}
<div class="alert alert-info text-center p-4 shadow-sm">
    <h4>🗳️ You have already voted!</h4>
    <p class="mb-0">Your vote has been securely recorded.</p>
    <a href="{{ url_for('results') }}" class="btn btn-primary mt-3 btn-lg">View Results</a>
</div>
{% else %}
<div class="row justify-content-center">
    <div class="col-md-8 col-lg-6">
        <div class="card shadow-lg border-0">
            <div class="card-header bg-primary text-white text-center p-3">
                <h5 class="mb-0">Select a Candidate for Sports Secretary</h5>
            </div>
            <div class="card-body p-4">
                <form method="POST" action="{{ url_for('cast_vote') }}">
                    <div class="list-group">
                        {% for candidate in candidates %}
                            <label class="list-group-item list-group-item-action d-flex align-items-center mb-3 p-4 rounded-3 shadow-sm" for="candidate{{ candidate.id }}" style="cursor: pointer;">
                                <input class="form-check-input me-4" type="radio" name="candidate" value="{{ candidate.id }}" id="candidate{{ candidate.id }}" required style="transform: scale(1.5);">
                                
                                <!-- Logo Display with Animation Class -->
                                <img src="{{ candidate.photo_url }}" 
                                     alt="{{ candidate.name }} Logo" 
                                     class="rounded-circle me-4 shadow-sm animated-logo" 
                                     style="width: 100px; height: 100px; object-fit: cover; " 
                                     onerror="this.onerror=null; this.src='https://placehold.co/100x100/dc3545/ffffff?text=X';">
                                
                                <div class="flex-grow-1">
                                    <h5 class="mb-0 fw-bold text-dark">{{ candidate.name }}</h5>
                                    <p class="text-muted mb-0">{{ candidate.position }}</p>
                                </div>
                                <span class="badge bg-primary fs-6 p-2">Candidate ID: {{ candidate.id }}</span>
                            </label>
                        {% endfor %}
                    </div>
                    <button type="submit" class="btn btn-success w-100 btn-lg mt-4">Securely Submit Vote</button>
                </form>
            </div>
        </div>
    </div>
</div>
{% endif %}
""")

SUCCESS_HTML = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
<div class="row justify-content-center">
    <div class="col-md-6">
        <div class="alert alert-success text-center p-5 shadow-lg border-0">
            <h1 class="display-3 mb-4">✅</h1>
            <h4 class="fw-bold mb-3">Your vote has been recorded successfully!</h4>
            <p class="lead">Thank you for participating in the election and exercising your right to vote.</p>
            <a href="{{ url_for('results') }}" class="btn btn-primary mt-4 btn-lg px-5">View Live Results</a>
        </div>
    </div>
</div>
""")

RESULTS_HTML = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
<h2 class="text-center mb-5 fw-bold">Election Results Dashboard</h2>
<div class="row justify-content-center mb-5">
    <div class="col-md-8 col-lg-6">
        <div class="card shadow-lg border-0 p-3">
            <div class="card-body text-center">
                <h5 class="text-muted">Total Votes Cast</h5>
                <strong class="display-4 text-primary">{{ total_votes }}</strong>
            </div>
        </div>
    </div>
</div>

<div class="row justify-content-center mb-5">
    <div class="col-md-10 col-lg-8">
        <div class="card shadow-lg border-0 p-4">
            <h4 class="card-title text-center mb-4">Vote Distribution Chart</h4>
            <div style="max-height: 400px;"><canvas id="resultChart"></canvas></div>
        </div>
    </div>
</div>

<div class="row justify-content-center">
    <div class="col-md-10 col-lg-8">
        <h4 class="text-center mb-3">Detailed Candidate Breakdown</h4>
        <table class="table table-striped table-hover bg-white shadow-sm rounded">
            <thead class="table-dark">
                <tr>
                    <th>ID</th>
                    <th>Logo</th>
                    <th>Candidate</th>
                    <th>Position</th>
                    <th>Votes</th>
                    <th>Percentage</th>
                </tr>
            </thead>
            <tbody>
                {% for candidate in candidates %}
                <tr>
                    <td><span class="badge bg-secondary">{{ candidate.id }}</span></td>
                    <td>
                        <!-- Logo Display (No Animation in table for stability) -->
                        <img src="{{ candidate.photo_url }}" 
                             alt="{{ candidate.name }} Logo" 
                             class="rounded-circle" 
                             style="width: 60px; height: 60px; object-fit: cover; background-color: #e9ecef; padding: 5px;" 
                             onerror="this.onerror=null; this.src='https://placehold.co/60x60/dc3545/ffffff?text=X';">
                    </td>
                    <td><strong>{{ candidate.name }}</strong></td>
                    <td>{{ candidate.position }}</td>
                    <td><span class="badge bg-primary fs-6">{{ candidate.votes }}</span></td>
                    <td>
                        <div class="progress" style="height: 20px;">
                            <div class="progress-bar" role="progressbar" style="width: {{ (candidate.votes / total_votes * 100) if total_votes > 0 else 0 }}%;" aria-valuenow="{{ candidate.votes }}" aria-valuemin="0" aria-valuemax="{{ total_votes }}">
                                {{ "%.1f"|format((candidate.votes / total_votes * 100) if total_votes > 0 else 0) }}%
                            </div>
                        </div>
                    </td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
    </div>
</div>
<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
<script>
document.addEventListener('DOMContentLoaded', function() {
    const ctx = document.getElementById('resultChart').getContext('2d');
    const labelsData = {{ labels | safe }};
    const votesData = {{ votes | safe }};

    const backgroundColors = [
        'rgba(40, 167, 69, 0.8)',
        'rgba(54, 162, 235, 0.8)',
        'rgba(255, 206, 86, 0.8)',
        'rgba(75, 192, 192, 0.8)',
        'rgba(153, 102, 255, 0.8)',
        'rgba(255, 159, 64, 0.8)'
    ];

    const chart = new Chart(ctx, {
        type: 'pie',
        data: {
            labels: labelsData,
            datasets: [{
                data: votesData,
                backgroundColor: backgroundColors.slice(0, labelsData.length),
                hoverOffset: 10
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    position: 'top',
                    labels: {
                        font: { size: 14 }
                    }
                },
                tooltip: {
                    callbacks: {
                        label: function(context) {
                            let label = context.label || '';
                            if (label) {
                                label += ': ';
                            }
                            if (context.parsed !== null) {
                                const total = votesData.reduce((a, b) => a + b, 0);
                                const percentage = (context.parsed / total * 100).toFixed(1);
                                label += context.parsed + ' votes (' + percentage + '%)';
                            }
                            return label;
                        }
                    }
                }
            }
        }
    });
});
</script>
""")

ADMIN_LOGIN_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Admin Login</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.2/dist/css/bootstrap.min.css" rel="stylesheet">
</head>
<body class="bg-primary d-flex align-items-center justify-content-center" style="height:100vh;">
<div class="card shadow-lg p-4" style="width: 380px;">
    <div class="card-body">
        <h4 class="text-center mb-4 fw-bold text-dark">E-Voting Admin Access 🔑</h4>
        {% if error %}<div class="alert alert-danger">{{ error }}</div>{% endif %}
        <form method="POST">
            <div class="mb-3">
                <label for="username" class="form-label">Username</label>
                <input type="text" name="username" id="username" class="form-control form-control-lg" placeholder="admin" required>
            </div>
            <div class="mb-4">
                <label for="password" class="form-label">Password</label>
                <input type="password" name="password" id="password" class="form-control form-control-lg" placeholder="******" required>
            </div>
            <button type="submit" class="btn btn-dark w-100 btn-lg">Admin Login</button>
        </form>
        <div class="text-center mt-3">
            <a href="{{ url_for('login') }}" class="text-muted small">← Back to Voter Login</a>
        </div>
    </div>
</div>
</body>
</html>
"""

ADMIN_DASHBOARD_HTML = BASE_TEMPLATE.replace("{% block content %}{% endblock %}", """
<h2 class="text-center mb-5 fw-bold">🛠️ Admin Dashboard</h2>

<div class="row">
    <div class="col-lg-6 mb-4">
        <div class="card shadow">
            <div class="card-header bg-success text-white">
                <h4 class="mb-0">Registered Voters ({{ voters|length }})</h4>
            </div>
            <div class="card-body">
                <div class="table-responsive" style="max-height: 400px; overflow-y: auto;">
                    <table class="table table-sm table-hover mb-0">
                        <thead class="table-light">
                            <tr>
                                <th>Voter ID</th>
                                <th>Email</th>
                                <th>Voted?</th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for voter in voters %}
                            <tr class="{{ 'table-success' if voter.has_voted else 'table-warning' }}">
                                <td>{{ voter.voter_id }}</td>
                                <td>{{ voter.email }}</td>
                                <td>{{ "✅" if voter.has_voted else "❌" }}</td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>

    <div class="col-lg-6 mb-4">
        <div class="card shadow">
            <div class="card-header bg-primary text-white">
                <h4 class="mb-0">Candidates & Votes ({{ candidates|length }})</h4>
            </div>
            <div class="card-body">
                <div class="table-responsive" style="max-height: 400px; overflow-y: auto;">
                    <table class="table table-sm table-hover mb-0">
                        <thead class="table-light">
                            <tr>
                                <th>ID</th>
                                <th>Candidate</th>
                                <th>Position</th>
                                <th>Votes</th>
                            </tr>
                        </thead>
                        <tbody>
                            {% for candidate in candidates %}
                            <tr>
                                <td><span class="badge bg-secondary">{{ candidate.id }}</span></td>
                                <td><strong>{{ candidate.name }}</strong></td>
                                <td>{{ candidate.position }}</td>
                                <td><span class="badge bg-dark fs-6">{{ candidate.votes }}</span></td>
                            </tr>
                            {% endfor %}
                        </tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>
</div>

<div class="text-center mt-4 p-3 bg-light rounded-3 shadow-sm">
    <a href="{{ url_for('results') }}" class="btn btn-success btn-lg me-3 px-5">View Full Results</a>
    <a href="{{ url_for('admin_logout') }}" class="btn btn-danger btn-lg px-5">Logout</a>
</div>
""")

# ---------- ROUTES (User) ----------
@app.route('/')
def home():
    """Main voting page."""
    # Check for active voter session
    if 'voter_id' not in session:
        return redirect(url_for('login'))
    
    voter = Voter.query.filter_by(voter_id=session['voter_id']).first()
    if not voter:
        session.pop('voter_id', None)
        return redirect(url_for('login'))
    
    candidates = Candidate.query.all()
    # Pass whether the voter has already voted to the template
    return render_template_string(INDEX_HTML, candidates=candidates, has_voted=voter.has_voted)

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Handles voter login via email/OTP initiation."""
    if request.method == 'POST':
        user_email = request.form.get('email', '').strip().lower()
        if not user_email:
            return render_template_string(LOGIN_HTML, error="Email is required.")
        
        # Check if voter exists, create new one if not (auto-registration/lookup)
        voter = Voter.query.filter_by(email=user_email).first()
        if not voter:
            voter = Voter(
                email=user_email,
                voter_id=generate_random_voter_id(),
                name=user_email.split('@')[0].title() # Use email part as name placeholder
            )
            db.session.add(voter)
            db.session.commit()
        
        # Generate and store OTP (valid for 5 minutes / 300 seconds)
        otp_code = generate_otp()
        voter.otp = otp_code
        voter.otp_expiry = time.time() + 300
        db.session.commit()
        
        # Attempt to send email
        if send_otp_email(voter.email, otp_code):
            session['temp_voter_email'] = voter.email # Store email temporarily for OTP verification
            return redirect(url_for('verify_otp'))
        else:
            # NOTE: For Canvas environment, this path is common since external SMTP is blocked.
            # We allow it to proceed for testing the UI, but log the failure.
            print(f"DEBUG: Failed to send email to {voter.email}. Assuming successful delivery for testing purposes.")
            session['temp_voter_email'] = voter.email # Still allow verification for testing
            return redirect(url_for('verify_otp'))
    
    return render_template_string(LOGIN_HTML)

@app.route('/verify-otp', methods=['GET', 'POST'])
def verify_otp():
    """Handles OTP submission and final authentication."""
    voter_email = session.get('temp_voter_email')
    if not voter_email:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        user_otp = request.form.get('otp', '').strip()
        voter = Voter.query.filter_by(email=voter_email).first()
        
        # Check OTP validity
        is_valid = voter and voter.otp == user_otp and time.time() < voter.otp_expiry
        
        if is_valid:
            # Successful login: set permanent session, clear temporary data
            session['voter_id'] = voter.voter_id
            session.pop('temp_voter_email', None)
            voter.otp = None
            voter.otp_expiry = None
            db.session.commit()
            return redirect(url_for('home'))
        else:
            return render_template_string(OTP_HTML, error="Invalid or expired OTP. Please try logging in again.")
    
    return render_template_string(OTP_HTML)

@app.route('/vote', methods=['POST'])
def cast_vote():
    """Handles the actual vote submission."""
    voter_id = session.get('voter_id')
    if not voter_id:
        return redirect(url_for('login'))
    
    voter = Voter.query.filter_by(voter_id=voter_id).first()
    if not voter:
        session.pop('voter_id', None)
        return redirect(url_for('login'))
    
    # Double check if voter has already voted (important for security)
    if voter.has_voted:
        return redirect(url_for('success'))
    
    candidate_id = request.form.get('candidate')
    
    # Ensure candidate ID is a valid integer and exists
    try:
        candidate_id = int(candidate_id)
    except (TypeError, ValueError):
        return redirect(url_for('home')) # Invalid candidate selection
        
    candidate = Candidate.query.get(candidate_id)
    
    if candidate:
        # Tally the vote and mark the voter as having voted
        candidate.votes += 1
        voter.has_voted = True
        db.session.commit()
        return redirect(url_for('success'))
    
    return redirect(url_for('home'))

@app.route('/success')
def success():
    """Display success message after voting."""
    return render_template_string(SUCCESS_HTML)

@app.route('/results')
def results():
    """Display live election results with Chart.js."""
    candidates = Candidate.query.order_by(Candidate.votes.desc()).all()
    total_votes = sum(c.votes for c in candidates)
    
    # Prepare data for Chart.js in JSON format
    labels = json.dumps([f"{c.name} ({c.position})" for c in candidates])
    votes = json.dumps([c.votes for c in candidates])
    
    return render_template_string(RESULTS_HTML, 
                                 candidates=candidates, 
                                 total_votes=total_votes,
                                 labels=labels,
                                 votes=votes)

# ---------- ADMIN ROUTES ----------
@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    """Admin login handler."""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        admin = Admin.query.filter_by(username=username).first()
        
        if admin and admin.check_password(password):
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        else:
            return render_template_string(ADMIN_LOGIN_HTML, error="Invalid credentials")
    
    return render_template_string(ADMIN_LOGIN_HTML)

@app.route('/admin-dashboard')
def admin_dashboard():
    """Admin dashboard to view all data."""
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))

    voters = Voter.query.order_by(Voter.id).all()
    candidates = Candidate.query.order_by(Candidate.votes.desc()).all()
    return render_template_string(ADMIN_DASHBOARD_HTML, voters=voters, candidates=candidates)

@app.route('/admin-logout')
def admin_logout():
    """Admin logout handler."""
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))

# ---------- DB & SEED ----------

# Base64 encoded SVGs for distinct sports objects
LOGO_SOCCER_BALL = 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0iIzAwMDAwMCI+PHBhdGggZD0iTTEyIDJDNjQuNDc3IDIgMiA2LjQ3NyAyIDEyczQuNDc3IDEwIDEwIDEwIDEwLTQuNDc3IDEwLTEwUzE3LjUyMyAyIDEyIDJ6bTAgMThhOCAyIDAgMSAxIDAtMTYgOCAyIDAgMCAxIDAgMTZ6TTEyIDE3bDQuNS0yLjVWOS41TDEyIDdsLTQuNSAyLjV2NUwxMiAxNC41bDIuNS0xLjUtMi41LTEuNS0yLjUgMS41IDIuNSAxLjV6Ii8+PC9zdmc+'
LOGO_BASKETBALL = 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0iI2ZmMzhhMiI+PHBhdGggZD0iTTEyIDJDNjQuNDggMiAyIDYuNDggMiAxMnM0LjQ4IDEwIDEwIDEwIDEwLTQuNDggMTAtMTBTMTcuNTIgMiAxMiAyem0wIDE4Yy00LjQxIDAtOC0zLjU5LTgtOHMzLjU5LTggOC04IDggMy41OSA4IDgtMy41OSA4LTggOHptLTIuODItMTMuNjdsNC42NCA0LjY0LTQuNjQgNC42NFY2LjMzek0xNC44MiAxNy42N2wtNC42NC00LjY0IDQuNjQtNC42NHY5LjI4ek0xMiA0Yy0zLjE1IDAtNS43NCAyLjExLTYuNTcgNUgxOC41N2MtLjgzLTIuODktMy40Mi01LTYuNTctNXpNNCAxMmMwLS41NS4wNS0xLjA5LjE1LTEuNjFMMy40MSAxMS44NWwuMjMtLjAxYy41Mi0uMzggMS4yNi0uODIgMi0xLjI4VjkuNTdsMS42OC0xLjAzVjYuMzNjLjgyLTIuMTggMi45Mi00LjMzIDUuMzItNC4zM2wtLjY1LS4xNyAyLjM0LTQuODhMMTYuOTggMi44Yy0uMi4xOS0uNDEuMzgtLjYxLjU3LS44OSAxLjY2LTIuNDIgMy00LjE2IDMuNTZMOC4yMSAzLjQ5QzcuNDggMy4wMiA3LjA5IDIuMzMgNy4xIDAuNzVjLjAxLS42My4xMy0xLjIzLjM3LTEuNzkzLjIzLS41LjQyLTEuMS43Mi0xLjcyLS4xNi0uNjEtLjQ2LTEuMTYtLjg4LTEuNjZsLS41Ny0uNjZjLTEuMjUgMS4wMS0yLjA1IDIuMTktMi40MSAzLjVsLS4yNSAxLjA1Yy0uMDQuMDQtLjA3LjA5LS4xLjEzQzQuMzcgNC4wNSA0LjM5IDIuOTIgNC4zOCAyLjQ2eiIgLz48L3N2Zz4='
LOGO_RUNNING_SHOE = 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0iIzE3YTJiOCI+PHBhdGggZD0iTTIxIDcuNWMwLS4yOC0uMjItLjUtLjUtLjVIMTlWNmMwLS41NS0uNDUtMS0xLTFINy41Yy0uMzQgMC0uNjcuMTctLjg2LjQ0bC01LjQ5IDcuNDJjLS4yMi4zLS4yMi42OCAwIC45OGw1LjQ5IDcuNDJjLjE5LjI3LjUyLjQ0Ljg2LjQ0SDE4Yy41NSAwIDEtLjQ1IDEtMXYtMS41aDEuNWMuMjggMCAuNS0uMjIuNS0uNXYtNHptLTguNSA3SDExYy0uNTUgMC0xLS40NS0xLTFzLjQ1LTEgMS0xaDEuNWMuNTUgMCAxIC40NSAxIDFzLS40NSAxLTEgMXpNMjMgNi43NWMwLS40MS0uMzQtLjc1LS43NS0uNzVIN1YuNzVjMC0uNDEtLjM0LS43NS0uNzUtLjc1SDMuNzVjLS42MyAwLTEuMjUuMjctMS42Ny43Mi0uNDIuNDUtLjYzIDEuMDctLjYxIDEuNjhWMTcuNzVjMCAuNjEuMjEgMS4yMy42MSAxLjY4LjQyLjQ1IDEuMDQuNzIgMS42Ny43Mmg2LjUzVjEzLjJjMC0uNDEtLjM0LS43NS0uNzUtLjc1aC0xLjVjLS40MSAwLS43NS0uMzQtLjc1LS43NXMuMzQtLjc1Ljc1LS43NWgxLjVjLjQxIDAgLjc1LS4zNCAuNzUtLjc1VjguMjVsLjAxLS4wMSAxLjMtLjk2QzE2Ljc1IDYuNDUgMTcuNSAxMCAxNy41IDE0LjI1VjE4aDMuNTVjLjQxIDAgLjc1LS4zNC43NS0uNzVWMTEuNTljMC0uNTYtLjIyLTEuMDQtLjYxLTEuMzhMMTkuNzUgOS41TDIxLjcgOC4zNGwuMTYtLjE1Yy40Ni0uNDEuNzQtMS4wMy43NC0xLjc2em0tMSAxMS41YzAgLjE1LS4xLjI1LS4yNS4yNUgxLjI1Yy0uMTUgMC0uMjUtLjEtLjI1LS4yNVYxLjI1Yy0uMjItLjM3LS4wNy0uOC4yOC0xLjA3LjQxLS4zMiAxLjEzLS4zMiAxLjU1IDBsNC41IDQuNVMxMC4yNSAxIDkuNjkgMS4yM2MtLjU3LS4wNi0xLjE3LS4xLTEuOC0uMTRaIi8+PC9zdmc+'
LOGO_GOLD_TROPHY = 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbD0iI2ZmY2E0YSI+PHBhdGggZD0iTTE4IDJoLTN2Mi41SDlWMkgyYy0xLjEgMC0yIC45LTIgMnYyYzAgMS4xLjkgMiAyIDJoMnY0YzAgMS4xLS45IDItMiAyaDJ2M2gxMnYtM2gtMmMtMS4xIDAtMi0uOS0yLTJWOGgyYzEuMSAwIDItLjkgMi0yVjRjMC0xLjEtLjktMi0yLTJ6TTggNlY0aDN2Mkg4em0xMiA2di00aDJjMC0uNTUuNDUtMSAxLTFWMjVjMCAxLjEtLjkgMi0yIDJILTNjLTEuMSAwLTItLjktMi0yVjEzYzAtLjU1LjQ1LTEgMS0xaDJ6Ii8+PC9zdmc+'

def create_db_and_populate():
    """Initializes the database and adds default data."""
    with app.app_context():
        # Drop and create all tables for a clean start
        db.drop_all() 
        db.create_all()
        
        if Candidate.query.count() == 0:
            db.session.add_all([
                Candidate(
                    name='SAGAR MENON', 
                    position='Sports Secretary', 
                    photo_url=LOGO_SOCCER_BALL
                ),
                Candidate(
                    name='SUYASH MHATRE', 
                    position='Sports Secretary', 
                    photo_url=LOGO_BASKETBALL
                ),
                Candidate(
                    name='YASH BHOIR', 
                    position='Sports Secretary', 
                    photo_url=LOGO_RUNNING_SHOE
                ),
                Candidate(
                    name='Advait Kurup', 
                    position='Sports Secretary', 
                    photo_url=LOGO_GOLD_TROPHY
                )
            ])
            db.session.commit()
            print("[✓] Candidates (Unique Animated Logos) added to the database.")

        # add default admin if not present
        if Admin.query.count() == 0:
            default_admin = Admin(username='admin')
            default_admin.set_password('admin123')  # default password
            db.session.add(default_admin)
            db.session.commit()
            print("[✓] Default admin created (username: admin, password: admin123).")

# --- Run App ---
if __name__ == '__main__':
    create_db_and_populate()
    print("--------------------------------------------------")
    print("🌐 Running E-Voting System at http://127.0.0.1:5000")
    print("📧 Admin Login: http://127.0.0.1:5000/admin-login")
    print("   Username: admin | Password: admin123")
    print("--------------------------------------------------")
    app.run(debug=True)
