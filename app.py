from flask import Flask
from flask import render_template
from flask import request
from flask import redirect
from flask import url_for
from flask import flash

import os
import pymysql
import boto3

from dotenv import load_dotenv

# =====================================
# LOAD ENVIRONMENT VARIABLES
# =====================================

load_dotenv()

MYSQL_HOST = os.getenv("MYSQL_HOST")
MYSQL_USER = os.getenv("MYSQL_USER")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD")
MYSQL_DB = os.getenv("MYSQL_DB")

AWS_BUCKET_NAME = os.getenv("AWS_BUCKET_NAME")
AWS_REGION = os.getenv("AWS_REGION")

# =====================================
# FLASK APP
# =====================================

app = Flask(__name__)
app.secret_key = "meditrack_secret_key"

# =====================================
# MYSQL CONNECTION
# =====================================

def get_connection():

    return pymysql.connect(
        host=MYSQL_HOST,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DB,
        cursorclass=pymysql.cursors.DictCursor
    )

# =====================================
# AWS S3 CLIENT
# =====================================

s3 = boto3.client("s3")

def upload_file_to_s3(file):

    if file.filename == "":
        return None

    filename = file.filename

    s3.upload_fileobj(
        file,
        AWS_BUCKET_NAME,
        filename
    )

    image_url = (
        f"https://{AWS_BUCKET_NAME}.s3."
        f"{AWS_REGION}.amazonaws.com/"
        f"{filename}"
    )

    return image_url

# =====================================
# DASHBOARD
# =====================================

@app.route("/")
def dashboard():

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT COUNT(*) AS total FROM equipment"
    )

    total_equipment = cursor.fetchone()["total"]

    cursor.execute("""
        SELECT status,
        COUNT(*) AS count
        FROM equipment
        GROUP BY status
    """)

    status_counts = cursor.fetchall()

    cursor.execute("""
        SELECT COUNT(*) AS overdue
        FROM maintenance_log
        WHERE next_due_date < CURDATE()
    """)

    overdue = cursor.fetchone()["overdue"]

    conn.close()

    return render_template(
        "dashboard.html",
        total_equipment=total_equipment,
        status_counts=status_counts,
        overdue=overdue
    )

# =====================================
# EQUIPMENT LIST
# =====================================

@app.route("/equipment")
def equipment_list():

    department = request.args.get("department")
    status = request.args.get("status")

    conn = get_connection()
    cursor = conn.cursor()

    query = """
    SELECT *
    FROM equipment
    WHERE 1=1
    """

    params = []

    if department:

        query += """
        AND department=%s
        """

        params.append(department)

    if status:

        query += """
        AND status=%s
        """

        params.append(status)

    cursor.execute(query, tuple(params))

    equipment = cursor.fetchall()

    conn.close()

    return render_template(
        "equipments_list.html",
        equipment=equipment
    )

# =====================================
# ADD EQUIPMENT
# =====================================

@app.route(
    "/equipment/add",
    methods=["GET", "POST"]
)
def add_equipment():

    if request.method == "POST":

        image = request.files["image"]

        image_url = upload_file_to_s3(image)

        conn = get_connection()
        cursor = conn.cursor()

        sql = """
        INSERT INTO equipment
        (
            equipment_name,
            serial_number,
            department,
            purchase_date,
            status,
            image_url
        )
        VALUES
        (%s,%s,%s,%s,%s,%s)
        """

        values = (

            request.form["equipment_name"],

            request.form["serial_number"],

            request.form["department"],

            request.form["purchase_date"],

            request.form["status"],

            image_url
        )

        cursor.execute(sql, values)

        conn.commit()

        conn.close()

        flash("Equipment Added Successfully")

        return redirect(
            url_for("equipment_list")
        )

    return render_template(
        "add_equipment.html"
    )

# =====================================
# EQUIPMENT DETAILS
# =====================================

@app.route("/equipment/<int:id>")
def equipment_details(id):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT *
        FROM equipment
        WHERE equipment_id=%s
        """,
        (id,)
    )

    equipment = cursor.fetchone()

    cursor.execute(
        """
        SELECT *
        FROM maintenance_log
        WHERE equipment_id=%s
        ORDER BY maintenance_date DESC
        """,
        (id,)
    )

    logs = cursor.fetchall()

    conn.close()

    return render_template(
        "equipment_details.html",
        equipment=equipment,
        logs=logs
    )

# =====================================
# ADD MAINTENANCE
# =====================================

@app.route(
    "/maintenance/add/<int:id>",
    methods=["GET", "POST"]
)
def add_maintenance(id):

    if request.method == "POST":

        conn = get_connection()
        cursor = conn.cursor()

        sql = """
        INSERT INTO maintenance_log
        (
            equipment_id,
            maintenance_date,
            technician_name,
            issue_reported,
            resolution_notes,
            next_due_date
        )
        VALUES
        (%s,%s,%s,%s,%s,%s)
        """

        values = (

            id,

            request.form["maintenance_date"],

            request.form["technician_name"],

            request.form["issue_reported"],

            request.form["resolution_notes"],

            request.form["next_due_date"]
        )

        cursor.execute(
            sql,
            values
        )

        conn.commit()

        conn.close()

        flash("Maintenance Record Added")

        return redirect(
            url_for(
                "equipment_details",
                id=id
            )
        )

    return render_template(
        "add_maintainance.html",
        equipment_id=id
    )

# =====================================
# UPDATE STATUS
# =====================================

@app.route(
    "/equipment/status/<int:id>",
    methods=["POST"]
)
def update_status(id):

    status = request.form["status"]

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        UPDATE equipment
        SET status=%s
        WHERE equipment_id=%s
        """,
        (status, id)
    )

    conn.commit()

    conn.close()

    flash("Status Updated")

    return redirect(
        url_for("equipment_list")
    )

# =====================================
# DELETE EQUIPMENT
# =====================================

@app.route(
    "/equipment/delete/<int:id>"
)
def delete_equipment(id):

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        DELETE FROM equipment
        WHERE equipment_id=%s
        """,
        (id,)
    )

    conn.commit()

    conn.close()

    flash("Equipment Deleted")

    return redirect(
        url_for("equipments_list")
    )

# =====================================
# MAIN
# =====================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )