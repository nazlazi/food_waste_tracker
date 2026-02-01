from flask import Flask, render_template, request, redirect, send_file
import sqlite3
import pandas as pd
from datetime import datetime

app = Flask(__name__)
DB = "food_waste.db"

# ---------- Initialize DB ----------
def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    # Table for items
    c.execute('''
        CREATE TABLE IF NOT EXISTS items(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            unit TEXT NOT NULL
        )
    ''')
    # Table for records
    c.execute('''
        CREATE TABLE IF NOT EXISTS records(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER,
            date TEXT,
            amount REAL,
            FOREIGN KEY(item_id) REFERENCES items(id)
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# ---------- Routes ----------

@app.route("/", methods=["GET","POST"])
def index():
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("SELECT * FROM items")
    items = c.fetchall()
    today = datetime.today().strftime("%Y-%m-%d")
    selected_date = request.args.get("date", today)

    if request.method == "POST":
        for item in items:
            key = f"amount_{item[0]}"
            if key in request.form and request.form[key]:
                amount = float(request.form[key])
                # Check if record exists for this item/date
                c.execute("SELECT id FROM records WHERE item_id=? AND date=?", (item[0], selected_date))
                existing = c.fetchone()
                if existing:
                    c.execute("UPDATE records SET amount=? WHERE id=?", (amount, existing[0]))
                else:
                    c.execute("INSERT INTO records(item_id, date, amount) VALUES(?,?,?)", (item[0], selected_date, amount))
        conn.commit()
        conn.close()
        return redirect(f"/?date={selected_date}")

    # Load records for selected date
    data = {}
    for item in items:
        c.execute("SELECT amount FROM records WHERE item_id=? AND date=?", (item[0], selected_date))
        res = c.fetchone()
        data[item[0]] = res[0] if res else ""
    conn.close()
    return render_template("index.html", items=items, data=data, today=today, selected_date=selected_date)

# ---------- Admin ----------
ADMIN_PASSWORD = "admin123"

@app.route("/admin", methods=["GET","POST"])
def admin():
    password = request.args.get("password","")
    if password != ADMIN_PASSWORD:
        return '''
        <form method="get">
        Password: <input type="password" name="password">
        <button>Login</button>
        </form>
        '''
    conn = sqlite3.connect(DB)
    c = conn.cursor()
    if request.method=="POST":
        name = request.form.get("new_item")
        unit = request.form.get("unit")
        if name and unit:
            c.execute("INSERT INTO items(name,unit) VALUES(?,?)", (name,unit))
            conn.commit()
    c.execute("SELECT * FROM items")
    items = c.fetchall()
    conn.close()
    return render_template("admin.html", items=items)

# ---------- Export ----------
@app.route("/export")
def export():
    conn = sqlite3.connect(DB)
    df_items = pd.read_sql("SELECT * FROM items", conn)
    df_records = pd.read_sql("SELECT * FROM records", conn)
    df = pd.merge(df_records, df_items, left_on="item_id", right_on="id", how="left")
    df = df[["date","name","amount","unit"]]
    filename = "food_waste.xlsx"
    df.to_excel(filename, index=False)
    conn.close()
    return send_file(filename, as_attachment=True)

# ---------- Run ----------
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000)

