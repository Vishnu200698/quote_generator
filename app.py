import os
import mysql.connector
from mysql.connector import Error
import requests
from flask import Flask, render_template, jsonify, request, redirect, url_for, session
from dotenv import load_dotenv

# Load environment variables
load_dotenv(dotenv_path=".env", override=True)

app = Flask(__name__)
# SECRET_KEY is required for sessions to work. 
# Ensure you have SECRET_KEY=your_random_string in your .env file
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')

API_KEY = os.getenv("API_KEY")
API_URL = "https://api.api-ninjas.com/v1/quotes"

# --- DATABASE CONNECTION FUNCTION ---
def get_db_connection():
    """Establishes a fresh connection to the database."""
    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_DATABASE")
        )
        return connection
    except Error as e:
        print(f"Error connecting to MySQL: {e}")
        return None

def fetch_quote():
    headers = {"X-Api-Key": API_KEY}
    try:
        response = requests.get(API_URL, headers=headers, timeout=5)
        if response.status_code == 200:
            return response.json()[0]
    except Exception as e:
        print("Quote API Error:", e)

    return {
        "quote": "Success is not final, failure is not fatal: it is the courage to continue that counts.",
        "author": "Winston Churchill",
        "category": "Motivation"
    }

# ---------------- ROUTES ---------------- #

@app.route('/')
def index():
    initial_quote = fetch_quote()
    
    # Check if user is logged in via Session
    if 'username' in session:
        current_user = session['username']
    else:
        current_user = "Guest"
        
    return render_template('index.html', quote=initial_quote, user=current_user)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        # 1. Get input from form
        identifier = request.form['user_identifier'] # Matches 'name' in HTML
        password = request.form['password']

        con = get_db_connection()
        if con is None: return "Database Error", 500

        try:
            cursor = con.cursor(dictionary=True)
            
            # 2. Check credentials (Username OR Email)
            query = "SELECT * FROM registration WHERE (username = %s OR email = %s) AND password = %s"
            cursor.execute(query, (identifier, identifier, password))
            user = cursor.fetchone()
            
            # Prepare to log the attempt
            log_cursor = con.cursor()
            
            if user:
                # --- SUCCESSFUL LOGIN ---
                
                # A. Save to Login History in Database
                log_query = "INSERT INTO login_logs (username_or_email, status) VALUES (%s, 'Success')"
                log_cursor.execute(log_query, (identifier,))
                con.commit()
                
                # B. Save to Session (Browser Memory)
                session['loggedin'] = True
                session['id'] = user['id']
                session['username'] = user['username']
                
                # Cleanup
                cursor.close()
                log_cursor.close()
                con.close()
                
                return redirect(url_for('index'))
            else:
                # --- FAILED LOGIN ---
                
                # A. Save Failure to Database
                log_query = "INSERT INTO login_logs (username_or_email, status) VALUES (%s, 'Failed')"
                log_cursor.execute(log_query, (identifier,))
                con.commit()
                
                cursor.close()
                log_cursor.close()
                con.close()
                
                return "Invalid Username/Email or Password"

        except Error as e:
            return f"Error: {e}", 500

    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def registration():
    if request.method == 'POST':
        user = request.form['username']
        email = request.form['email']
        password = request.form['password']

        con = get_db_connection()
        if con is None:
            return "Database connection failed.", 500
        
        try:
            cursor = con.cursor()
            # Insert new user
            query = "INSERT INTO registration (username, email, password) VALUES (%s, %s, %s)"
            cursor.execute(query, (user, email, password))
            con.commit()
            cursor.close()
            con.close()
            return redirect(url_for('login'))
        except Error as e:
            return f"An error occurred (User/Email might already exist): {e}", 500

    return render_template('signup.html')

@app.route('/logout')
def logout():
    # Clear session data
    session.pop('loggedin', None)
    session.pop('id', None)
    session.pop('username', None)
    return redirect(url_for('login'))

@app.route('/api/new-quote')
def new_quote():
    data = fetch_quote()
    return jsonify(data)

if __name__ == '__main__':
    app.run(debug=True)