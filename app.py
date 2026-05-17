from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from models import db, User
import joblib
import numpy as np
import re

# ================= APP INIT ================= #
app = Flask(__name__)
app.secret_key = "youthmind-secret-key"

## ================= DATABASE ================= #
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:YOUR_PASSWORD@localhost/youthmind'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

# ================= LOGIN MANAGER ================= #
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "auth"

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ================= LOAD ML MODEL ================= #
try:
    tfidf = joblib.load(r"D:\YouthMind\models\tfidf_vectorizer_step2.pkl")
    model = joblib.load(r"D:\YouthMind\models\svm_or_fallback_part4.joblib")
except:
    tfidf, model = None, None

target_columns = [
    'depression_percentage',
    'anxiety_percentage',
    'stress_percentage',
    'overall_mental_health_score'
]

# ================= HOME REDIRECT ================= #
@app.route('/')
def home():
    return redirect(url_for('auth'))

# ================= AUTH PAGE ================= #
@app.route('/auth')
def auth():
    return render_template('auth.html')

# ================= REGISTER ================= #
@app.route('/register', methods=['POST'])
def register():

    username = request.form.get('username')
    email = request.form.get('email')
    password = request.form.get('password')

    if not username or not email or not password:
        flash("All fields are required!", "danger")
        return redirect(url_for('auth'))

    if User.query.filter_by(username=username).first():
        flash("Username already exists!", "danger")
        return redirect(url_for('auth'))

    user = User(username=username, email=email)
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    flash("Account created successfully!", "success")
    return redirect(url_for('auth'))

# ================= LOGIN ================= #
@app.route('/login', methods=['POST'])
def login():

    username = request.form.get('username')
    password = request.form.get('password')

    if not username or not password:
        flash("Missing credentials!", "danger")
        return redirect(url_for('auth'))

    user = User.query.filter_by(username=username).first()

    if user and user.check_password(password):
        login_user(user)
        return redirect(url_for('chat'))

    flash("Invalid username or password!", "danger")
    return redirect(url_for('auth'))

# ================= CHAT PAGE ================= #
@app.route('/chat')
@login_required
def chat():
    return render_template('home.html', username=current_user.username)

# ================= LOGOUT ================= #
@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth'))

# ================= ML CHAT API ================= #
@app.route('/get_response', methods=['POST'])
@login_required
def get_response():

    if tfidf is None or model is None:
        return jsonify({'response': 'Model not loaded'})

    user_input = request.form.get('user_input', '').strip()

    if not user_input:
        return jsonify({'response': 'Please enter text'})

    text = user_input.lower()

    # simple greeting
    if any(g in text for g in ["hi", "hello", "hey"]):
        return jsonify({'response': f'Hello {current_user.username}!'})

    cleaned = re.sub(r'[^a-zA-Z ]', '', text)

    try:
        vector = tfidf.transform([cleaned])
        pred = model.predict(vector)

        pred = np.clip(pred, 0, 100)
        pred = dict(zip(target_columns, pred[0]))

        return jsonify({
            'response':
                f"Depression: {pred['depression_percentage']:.2f}%\n"
                f"Anxiety: {pred['anxiety_percentage']:.2f}%\n"
                f"Stress: {pred['stress_percentage']:.2f}%\n"
                f"Overall Score: {pred['overall_mental_health_score']:.2f}%"
        })

    except Exception as e:
        return jsonify({'response': f"Error: {str(e)}"})

# ================= RUN APP ================= #
if __name__ == '__main__':
    with app.app_context():
        db.create_all()

    app.run(debug=True)