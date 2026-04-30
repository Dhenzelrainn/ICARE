import sqlite3
import pandas as pd

conn = sqlite3.connect("users.db")

# ----------------------------
# 1. CLEAN STUDENTS (FROM ENROLLMENT)
# ----------------------------
enrollment = pd.read_sql_query("SELECT * FROM enrollment", conn)

students = pd.DataFrame({
    "student_id": enrollment["id"].astype(int),
    "name": enrollment["first_name"].fillna("") + " " + enrollment["last_name"].fillna(""),
    "age": enrollment["age"],
    "address": None,
    "year_enrolled": None,
    "graduated": 0,
    "section": None,
    "added_by": None,
    "created_at": enrollment["date_applied"]
})

students = students.drop_duplicates(subset=["student_id"])

students.to_csv("students_clean.csv", index=False)
print("✔ students_clean.csv exported")


# ----------------------------
# 2. CLEAN REPORTS (FK SAFE)
# ----------------------------
reports = pd.read_sql_query("SELECT * FROM reports", conn)

# ensure student_id is valid integer
reports["student_id"] = pd.to_numeric(reports["student_id"], errors="coerce")

# remove invalid FK rows
valid_ids = set(students["student_id"])
reports = reports[reports["student_id"].isin(valid_ids)]

# drop nulls
reports = reports.dropna(subset=["student_id"])

reports.to_csv("reports_clean.csv", index=False)
print("✔ reports_clean.csv exported")


# ----------------------------
# 3. CLEAN OTHER TABLES (SAFE EXPORT)
# ----------------------------
tables = [
    "activity",
    "admin_details",
    "admin_student",
    "attendance",
    "section",
    "teachers",
    "user"
]

for table in tables:
    try:
        df = pd.read_sql_query(f"SELECT * FROM {table}", conn)
        
        # generic cleanup
        df = df.drop_duplicates()
        df.to_csv(f"{table}_clean.csv", index=False)

        print(f"✔ {table}_clean.csv exported")

    except Exception as e:
        print(f"⚠ Skipped {table}: {e}")


conn.close()
print("🚀 Migration cleanup completed!")