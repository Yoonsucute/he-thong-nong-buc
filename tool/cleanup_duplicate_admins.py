"""Kiểm tra và dọn các tài khoản admin trùng trong database (chỉ xem trước, không tự xóa).

Mặc định chỉ liệt kê danh sách (--dry-run). Chỉ xóa khi truyền --delete và xác nhận.
Chạy từ thư mục he_thong_nong_buc:
  python tool/cleanup_duplicate_admins.py
  python tool/cleanup_duplicate_admins.py --delete
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app import get_db_connection  # noqa: E402


def _table_exists(cursor, table_name):
    cursor.execute("SHOW TABLES LIKE %s", (table_name,))
    return bool(cursor.fetchone())


def _columns(cursor, table_name):
    cursor.execute(f"SHOW COLUMNS FROM {table_name}")
    return {row["Field"] for row in cursor.fetchall()}


def inspect_admins(cursor):
    """Tìm tất cả tài khoản có quyền admin hoặc trùng username admin trong các bảng MySQL."""
    found = []
    admin_json = ROOT / "backend" / "instance" / "admin.json"
    primary_username = "admin"
    if admin_json.exists():
        try:
            data = json.loads(admin_json.read_text(encoding="utf-8"))
            primary_username = data.get("username") or "admin"
        except ValueError:
            pass

    if _table_exists(cursor, "app_users"):
        cols = _columns(cursor, "app_users")
        role_filter = "role = 'admin' OR is_admin = 1" if {"role", "is_admin"} <= cols else (
            "role = 'admin'" if "role" in cols else "is_admin = 1" if "is_admin" in cols else "1=1"
        )
        cursor.execute(f"SELECT * FROM app_users WHERE {role_filter} ORDER BY id ASC")
        for row in cursor.fetchall():
            found.append(("app_users", row))

    if _table_exists(cursor, "admins"):
        cursor.execute("SELECT * FROM admins ORDER BY id ASC")
        for row in cursor.fetchall():
            found.append(("admins", row))

    return primary_username, found


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Liệt kê và dọn tài khoản admin trùng trong database")
    parser.add_argument("--delete", action="store_true", help="Thực hiện xóa bản ghi trùng (mặc định chỉ xem)")
    parser.add_argument("--yes", action="store_true", help="Bỏ qua bước hỏi xác nhận khi dùng --delete")
    args = parser.parse_args()

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            primary_username, rows = inspect_admins(cursor)
            if not rows:
                print(f"Không tìm thấy bản ghi admin trùng nào trong MySQL (admin chính hiện tại: '{primary_username}' trong backend/instance/admin.json).")
                return
            print(f"Tìm thấy {len(rows)} bản ghi admin trong database:")
            by_table = {}
            for table, row in rows:
                print(f"  - [{table}] id={row.get('id')} username={row.get('username') or row.get('phone') or '-'} created_at={row.get('created_at')}")
                by_table.setdefault(table, []).append(row)

            to_delete = []
            for table, trows in by_table.items():
                if len(trows) > 1:
                    # Giữ lại bản ghi đầu tiên (lâu nhất), đánh dấu các bản ghi sau là trùng
                    for dup in trows[1:]:
                        to_delete.append((table, dup["id"]))

            if not to_delete:
                print("Mỗi bảng chỉ có 1 tài khoản admin, không có bản ghi trùng cần xóa.")
                return

            print(f"\nSẽ giữ lại bản ghi đầu tiên mỗi bảng và đánh dấu xóa {len(to_delete)} bản ghi trùng:")
            for table, row_id in to_delete:
                print(f"  * {table}.id = {row_id}")

            if not args.delete:
                print("\n[CHẾ ĐỘ XEM TRƯỚC] Chưa xóa dữ liệu nào. Chạy lại với --delete để xóa.")
                return

            if not args.yes:
                ans = input("Xác nhận xóa các bản ghi trùng trên? (gõ 'yes' để tiếp tục): ").strip().lower()
                if ans != "yes":
                    print("Đã hủy, không xóa dữ liệu nào.")
                    return

            for table, row_id in to_delete:
                cursor.execute(f"DELETE FROM {table} WHERE id = %s", (row_id,))
            conn.commit()
            print(f"Đã xóa {len(to_delete)} tài khoản admin trùng.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
