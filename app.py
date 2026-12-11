from flask import Flask, render_template, render_template_string, request, redirect, url_for, flash
import sqlite3
from datetime import datetime
from pathlib import Path

app = Flask(__name__)
app.secret_key = "scootyshare-private-key"

DB_PATH = Path(__file__).resolve().parent / "database.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def init_db():

    conn = get_db()

    # Rides Table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS repairs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repair_date TEXT NOT NULL,
    repair_details TEXT NOT NULL,
    repair_cost REAL NOT NULL,
    created_at TEXT NOT NULL
   )
    """)

    # Repairs Table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS repairs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            repair_date TEXT NOT NULL,
            repair_details TEXT NOT NULL,
            repair_cost REAL NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# ==========================================
# DASHBOARD
# ==========================================

@app.route("/")
def index():

    conn = get_db()

    total_rides = conn.execute(
        "SELECT COUNT(*) FROM rides"
    ).fetchone()[0]

    total_friends = conn.execute(
        "SELECT COUNT(DISTINCT friend_name) FROM rides"
    ).fetchone()[0]

    friends = conn.execute("""
        SELECT friend_name, COUNT(*) AS total
        FROM rides
        GROUP BY friend_name
        ORDER BY total DESC
    """).fetchall()

    recent_rides = conn.execute("""
        SELECT * FROM rides
        ORDER BY id DESC LIMIT 5
    """).fetchall()

    # Monthly Ride Analytics

    now = datetime.now()

    months = []

    for offset in range(5, -1, -1):

        month_index = now.year * 12 + now.month - 1 - offset

        year = month_index // 12
        month = month_index % 12 + 1

        month_key = f"{year}-{month:02d}"

        months.append((
            month_key,
            datetime(year, month, 1).strftime("%b %Y")
        ))

    monthly_data = conn.execute("""
        SELECT
            substr(ride_date, 1, 7) AS month,
            COUNT(*) AS total
        FROM rides
        GROUP BY month
    """).fetchall()

    monthly_dict = {
        row["month"]: row["total"]
        for row in monthly_data
    }

    monthly_labels = [item[1] for item in months]

    monthly_counts = [
        monthly_dict.get(item[0], 0)
        for item in months
    ]

    this_month_rides = monthly_counts[-1]

    # Repair Analytics

    total_repair_cost = conn.execute("""
        SELECT COALESCE(SUM(repair_cost), 0)
        FROM repairs
    """).fetchone()[0]

    total_repairs = conn.execute("""
        SELECT COUNT(*) FROM repairs
    """).fetchone()[0]

    last_repair = conn.execute("""
        SELECT repair_date
        FROM repairs
        ORDER BY repair_date DESC, id DESC
        LIMIT 1
    """).fetchone()

    recent_repairs = conn.execute("""
        SELECT * FROM repairs
        ORDER BY repair_date DESC, id DESC
        LIMIT 5
    """).fetchall()

    last_repair_date = (
        last_repair["repair_date"] if last_repair else "No repairs yet"
    )

    conn.close()

    return render_template(
        "index.html",
        total_rides=total_rides,
        total_friends=total_friends,
        friends=friends,
        recent_rides=recent_rides,

        monthly_labels=monthly_labels,
        monthly_counts=monthly_counts,
        this_month_rides=this_month_rides,

        total_repair_cost=total_repair_cost,
        total_repairs=total_repairs,
        last_repair_date=last_repair_date,
        recent_repairs=recent_repairs
    )


# ==========================================
# ADD RIDE
# ==========================================

@app.route("/add-ride", methods=["GET", "POST"])
def add_ride():

    if request.method == "POST":

        friend_name = request.form.get("friend_name", "").strip()
        ride_date = request.form.get("ride_date", "")
        ride_time = request.form.get("ride_time", "")
        note = request.form.get("note", "").strip()

        if not friend_name or not ride_date or not ride_time:
            flash("Please fill all required fields.", "error")
            return redirect(url_for("add_ride"))

        conn = get_db()

        conn.execute("""
            INSERT INTO rides
            (friend_name, ride_date, ride_time, note, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            friend_name,
            ride_date,
            ride_time,
            note,
            datetime.now().isoformat(timespec="seconds")
        ))

        conn.commit()
        conn.close()

        flash("Ride successfully recorded!", "success")

        return redirect(url_for("index"))

    return render_template("add_ride.html")


# ==========================================
# RIDE HISTORY
# ==========================================

@app.route("/history")
def history():

    search = request.args.get("search", "").strip()
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")
    sort = request.args.get("sort", "newest")

    query = "SELECT * FROM rides WHERE 1=1"
    params = []

    if search:
        query += " AND friend_name LIKE ?"
        params.append(f"%{search}%")

    if start_date:
        query += " AND ride_date >= ?"
        params.append(start_date)

    if end_date:
        query += " AND ride_date <= ?"
        params.append(end_date)

    if sort == "oldest":
        query += " ORDER BY ride_date ASC, ride_time ASC"
    else:
        query += " ORDER BY ride_date DESC, ride_time DESC"

    conn = get_db()

    rides = conn.execute(query, params).fetchall()

    total = len(rides)

    conn.close()

    return render_template(
        "history.html",
        rides=rides,
        search=search,
        start_date=start_date,
        end_date=end_date,
        sort=sort,
        total=total
    )


# ==========================================
# EDIT RIDE
# ==========================================

@app.route("/edit-ride/<int:ride_id>", methods=["GET", "POST"])
def edit_ride(ride_id):

    conn = get_db()

    ride = conn.execute(
        "SELECT * FROM rides WHERE id = ?",
        (ride_id,)
    ).fetchone()

    if ride is None:
        conn.close()
        flash("Ride not found.", "error")
        return redirect(url_for("history"))

    if request.method == "POST":

        friend_name = request.form.get("friend_name", "").strip()
        ride_date = request.form.get("ride_date", "")
        ride_time = request.form.get("ride_time", "")
        note = request.form.get("note", "").strip()

        if not friend_name or not ride_date or not ride_time:
            conn.close()
            flash("Please fill all required fields.", "error")
            return redirect(url_for("edit_ride", ride_id=ride_id))

        conn.execute("""
            UPDATE rides
            SET friend_name = ?,
                ride_date = ?,
                ride_time = ?,
                note = ?
            WHERE id = ?
        """, (
            friend_name,
            ride_date,
            ride_time,
            note,
            ride_id
        ))

        conn.commit()
        conn.close()

        flash("Ride updated successfully!", "success")

        return redirect(url_for("history"))

    conn.close()

    return render_template("edit_ride.html", ride=ride)


# ==========================================
# DELETE RIDE
# ==========================================

@app.route("/delete-ride/<int:ride_id>", methods=["POST"])
def delete_ride(ride_id):

    conn = get_db()

    conn.execute(
        "DELETE FROM rides WHERE id = ?",
        (ride_id,)
    )

    conn.commit()
    conn.close()

    flash("Ride deleted successfully.", "success")

    return redirect(url_for("history"))



# # ==========================================
# ADD REPAIR
# ==========================================

@app.route("/add-repair", methods=["GET", "POST"])
def add_repair():

    if request.method == "POST":

        repair_date = request.form.get("repair_date", "")
        repair_details = request.form.get("repair_details", "").strip()
        repair_cost = request.form.get("repair_cost", "")

        if not repair_date or not repair_details or not repair_cost:
            flash("Please fill all repair details.", "error")
            return redirect(url_for("add_repair"))

        try:
            repair_cost = float(repair_cost)

            if repair_cost < 0:
                raise ValueError

        except ValueError:
            flash("Please enter a valid repair cost.", "error")
            return redirect(url_for("add_repair"))

        conn = get_db()

        conn.execute("""
            INSERT INTO repairs
            (repair_date, repair_details, repair_cost, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            repair_date,
            repair_details,
            repair_cost,
            datetime.now().isoformat(timespec="seconds")
        ))

        conn.commit()
        conn.close()

        flash("Repair record added successfully!", "success")

        return redirect(url_for("repair_history"))

    return render_template("add_repair.html")
# ==========================================
# REPAIR HISTORY
# ==========================================

@app.route("/repair-history")
def repair_history():

    conn = get_db()

    repairs = conn.execute("""
        SELECT * FROM repairs
        ORDER BY repair_date DESC, id DESC
    """).fetchall()

    total_repairs = len(repairs)

    total_repair_cost = conn.execute("""
        SELECT COALESCE(SUM(repair_cost), 0)
        FROM repairs
    """).fetchone()[0]

    conn.close()

    return render_template(
        "repair_history.html",
        repairs=repairs,
        total_repairs=total_repairs,
        total_repair_cost=total_repair_cost
    )


# ==========================================
# EDIT REPAIR
# ==========================================

@app.route("/edit-repair/<int:repair_id>", methods=["GET", "POST"])
def edit_repair(repair_id):

    conn = get_db()

    repair = conn.execute(
        "SELECT * FROM repairs WHERE id = ?",
        (repair_id,)
    ).fetchone()

    if repair is None:
        conn.close()
        flash("Repair record not found.", "error")
        return redirect(url_for("repair_history"))

    if request.method == "POST":

        repair_date = request.form.get("repair_date", "")
        repair_details = request.form.get("repair_details", "").strip()
        repair_cost = request.form.get("repair_cost", "")

        if not repair_date or not repair_details or not repair_cost:
            conn.close()
            flash("Please fill all repair details.", "error")
            return redirect(url_for("edit_repair", repair_id=repair_id))

        try:
            repair_cost = float(repair_cost)

            if repair_cost < 0:
                raise ValueError

        except ValueError:
            conn.close()
            flash("Please enter a valid repair cost.", "error")
            return redirect(url_for("edit_repair", repair_id=repair_id))

        conn.execute("""
            UPDATE repairs
            SET repair_date = ?,
                repair_details = ?,
                repair_cost = ?
            WHERE id = ?
        """, (
            repair_date,
            repair_details,
            repair_cost,
            repair_id
        ))

        conn.commit()
        conn.close()

        flash("Repair record updated successfully!", "success")

        return redirect(url_for("repair_history"))

    conn.close()

    return render_template("edit_repair.html", repair=repair)


# ==========================================
# DELETE REPAIR
# ==========================================

@app.route("/delete-repair/<int:repair_id>", methods=["POST"])
def delete_repair(repair_id):

    conn = get_db()

    conn.execute(
        "DELETE FROM repairs WHERE id = ?",
        (repair_id,)
    )

    conn.commit()
    conn.close()

    flash("Repair record deleted successfully.", "success")

    return redirect(url_for("repair_history"))


# ==========================================
# RUN APPLICATION
# ==========================================



if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000, debug=True)