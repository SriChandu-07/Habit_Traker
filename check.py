import sqlite3

conn = sqlite3.connect('habits.db')
cursor = conn.cursor()
cursor.execute('SELECT username FROM users')
users = cursor.fetchall()
conn.close()
print("Existing usernames:", users)