"""Initialize production data with one administrator and the standard notices."""

import os
import sqlite3
import time
import uuid

from dotenv import load_dotenv
from passlib.context import CryptContext

load_dotenv()

from database import DB_PATH, migrate_phone_numbers, init_db
from phone_crypto import encrypt_phone

pwd_context = CryptContext(schemes=["sha256_crypt"], deprecated="auto")

ANNOUNCEMENTS = [
    "announcement1",
    "announcement2",
]


def now_str() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())


def seed() -> None:
    admin_password = "Aa12345"
    admin_phone = "13300000000"
    user_id_list = ["user1", "user2" ]
    user_name_list = ["name1","name2"]
    role = 'user'

    dormBuilding = None
    dormRoom = None
    skills = None

    conn = sqlite3.connect("dorm.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    try:
        migrate_phone_numbers(conn)
        for i in range(14):
            admin_id = str(uuid.uuid4())
            user_id = user_id_list[i]
            user_name = user_name_list[i]
            cursor.execute(
                """INSERT INTO users (id,name,password,role,studentId,dormBuilding,dormRoom,phone,skills,createdAt) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (admin_id,user_name,pwd_context.hash(admin_password),role,user_id,dormBuilding,dormRoom,encrypt_phone(admin_phone),skills,now_str(),),
            )
            print(f"已创建账号：{user_name}")

        added_announcements = 0
        for index, content in enumerate(ANNOUNCEMENTS, start=1):
            title = f"后勤公告{index}"
            exists = conn.execute(
                "SELECT 1 FROM announcements WHERE title = ? LIMIT 1", (title,)
            ).fetchone()
            if exists:
                continue
            conn.execute(
                """INSERT INTO announcements (id, title, content, authorId, createdAt)
                   VALUES (?, ?, ?, ?, ?)""",
                (str(uuid.uuid4()), title, content, admin_id, now_str()),
            )
            added_announcements += 1
        print(f"新增 {added_announcements} 条公告。")
        conn.commit()
        conn.close()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    seed()
