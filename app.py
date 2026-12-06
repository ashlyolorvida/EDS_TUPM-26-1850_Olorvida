import os
import json
from flask import Flask, render_template, redirect, url_for, flash, request, send_from_directory
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User
from forms import RegisterForm, LoginForm
from analysis.pipeline import run_full_pipeline, TABLE_OUT, STATIC_OUT, ANIM_OUT
from flask_wtf.csrf import CSRFProtect

app = Flask(__name__)
csrf = CSRFProtect(app)
# Keep secret key in environment variable with fallback placeholder for local setup
app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY', 'change-this-secret-key-in-env')
os.makedirs(app.instance_path, exist_ok=True)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(app.instance_path, 'app.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

with app.app_context():
    db.create_all()

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        if User.query.filter_by(email=form.email.data).first():
            flash('Email is already registered. Please sign in.', 'error')
            return redirect(url_for('register'))
        new_user = User(
            email=form.email.data,
            password=generate_password_hash(form.password.data)
        )
        db.session.add(new_user)
        db.session.commit()
        flash('Account created successfully! Please sign in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid email or password.', 'error')
    return render_template('login.html', form=form)

@app.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    return render_template('logout.html')

@app.route('/dashboard', methods=['GET', 'POST'])
@login_required
def dashboard():
    summary = None
    error_msg = None
    summary_file = os.path.join(TABLE_OUT, 'results_summary.json')

    if request.method == 'POST' or not os.path.exists(summary_file):
        try:
            summary = run_full_pipeline()
            flash('GRD-03 analysis pipeline executed successfully.', 'success')
        except Exception as e:
            error_msg = str(e)
            flash(f'Pipeline error: {error_msg}', 'error')

    if summary is None and os.path.exists(summary_file):
        with open(summary_file, 'r') as f:
            summary = json.load(f)

    return render_template('dashboard.html', summary=summary, error_msg=error_msg)

# Protected routes to serve generated plots & animations (Section VIII-C)
@app.route('/protected/static/<filename>')
@login_required
def protected_static(filename):
    return send_from_directory(STATIC_OUT, filename)

@app.route('/protected/animations/<filename>')
@login_required
def protected_animation(filename):
    return send_from_directory(ANIM_OUT, filename)

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

if __name__ == '__main__':
    app.run(debug=True)