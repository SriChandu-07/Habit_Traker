from flask import Flask, render_template, request, redirect, session
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_connection , init_db
from datetime import date, timedelta
app = Flask(__name__)
app.secret_key = 'change-this-to-something-random'
init_db()
def calculate_streak(habit_id, cursor):
    cursor.execute('SELECT date FROM checkins WHERE habit_id = ? ORDER BY date DESC', (habit_id,))
    dates_set = set(row[0] for row in cursor.fetchall())

    streak = 0
    current = date.today()
    while str(current) in dates_set:
        streak += 1
        current -= timedelta(days=1)
    return streak
import calendar as cal

@app.route('/habit/<int:habit_id>/calendar')
def habit_calendar(habit_id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM habits WHERE id = ? AND user_id = ?', (habit_id, session['user_id']))
    habit = cursor.fetchone()
    if not habit:
        conn.close()
        return "Habit not found", 404

    cursor.execute('SELECT date FROM checkins WHERE habit_id = ?', (habit_id,))
    checked_dates = set(row[0] for row in cursor.fetchall())
    conn.close()

    today = date.today()
    year, month = today.year, today.month

    month_days = cal.monthcalendar(year, month)
    month_name = cal.month_name[month]

    return render_template(
        'calendar.html',
        habit=habit,
        month_days=month_days,
        month_name=month_name,
        year=year,
        month=month,
        checked_dates=checked_dates,
        today=str(today)
    )

@app.route('/habit/<int:habit_id>/toggle/<date_str>', methods=['POST'])
def toggle_checkin(habit_id, date_str):
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM checkins WHERE habit_id = ? AND date = ?', (habit_id, date_str))
    existing = cursor.fetchone()

    if existing:
        cursor.execute('DELETE FROM checkins WHERE habit_id = ? AND date = ?', (habit_id, date_str))
    else:
        cursor.execute('INSERT INTO checkins (habit_id, date) VALUES (?, ?)', (habit_id, date_str))

    conn.commit()
    conn.close()
    return redirect(f'/habit/{habit_id}/calendar')

def calculate_longest_streak(habit_id, cursor):
    cursor.execute('SELECT date FROM checkins WHERE habit_id = ? ORDER BY date ASC', (habit_id,))
    dates = [row[0] for row in cursor.fetchall()]

    if not dates:
        return 0

    longest = 1
    current = 1

    for i in range(1, len(dates)):
        prev_date = date.fromisoformat(dates[i - 1])
        this_date = date.fromisoformat(dates[i])

        if (this_date - prev_date).days == 1:
            current += 1
            longest = max(longest, current)
        else:
            current = 1

    return longest

@app.route('/')
def home():
    if 'user_id' not in session:
        return redirect('/login')

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM habits WHERE user_id = ?', (session['user_id'],))
    habits = cursor.fetchall()

    habits_with_streaks = []
    for habit in habits:
        current_streak = calculate_streak(habit[0], cursor)
        longest_streak = calculate_longest_streak(habit[0], cursor)
        habits_with_streaks.append((habit[0], habit[2], current_streak, longest_streak))

    conn.close()
    return render_template('index.html', habits=habits_with_streaks, username=session['username'])

@app.route('/add', methods=['POST'])
def add_habit():
    if 'user_id' not in session:
        return redirect('/login')

    habit_name = request.form['habit_name']
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO habits (user_id, name) VALUES (?, ?)', (session['user_id'], habit_name))
    conn.commit()
    conn.close()
    return redirect('/')

@app.route('/checkin/<int:habit_id>', methods=['POST'])
def checkin(habit_id):
    if 'user_id' not in session:
        return redirect('/login')

    today = str(date.today())
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM checkins WHERE habit_id = ? AND date = ?', (habit_id, today))
    if not cursor.fetchone():
        cursor.execute('INSERT INTO checkins (habit_id, date) VALUES (?, ?)', (habit_id, today))
        conn.commit()
    conn.close()
    return redirect('/')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        hashed_password = generate_password_hash(password)

        conn = get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, hashed_password))
            conn.commit()
        except:
            conn.close()
            return "Username already taken. <a href='/signup'>Try again</a>"
        conn.close()
        return redirect('/login')

    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[2], password):
            session['user_id'] = user[0]
            session['username'] = user[1]
            return redirect('/')
        else:
            return "Invalid username or password. <a href='/login'>Try again</a>"

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT',5000))
    app.run(host='0.0.0.0',port=port)