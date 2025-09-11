import sqlite3
import datetime
import os

class DatabaseManager:
    def __init__(self, path, db_name="douyin_live.db"):
        db_path = os.path.join(path, db_name)
        self.conn = sqlite3.connect(db_path)
        self.cursor = self.conn.cursor()
        self.create_table()

    def create_table(self):
        """
        创建一个新的用户数据表，包含所有GUI表格中显示的字段。
        """
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                anchor_nickname TEXT,
                user_nickname TEXT,
                action TEXT,
                message TEXT,
                gift_value INTEGER,
                honor_level INTEGER,
                team_level INTEGER,
                following_count INTEGER,
                follower_count INTEGER,
                follow_status TEXT,
                gender TEXT,
                age INTEGER,
                ip_location TEXT,
                uid TEXT,
                douyin_id TEXT,
                sec_uid TEXT,
                avatar_url TEXT,
                timestamp TEXT
            )
        ''')
        self.conn.commit()

    def insert_users(self, users):
        """
        批量插入用户数据。
        """
        data = []
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for user in users:
            data.append((
                user.get("anchor_nickname"),
                user.get("user_nickname"),
                user.get("action"),
                user.get("message"),
                user.get("gift_value"),
                user.get("honor_level"),
                user.get("team_level"),
                user.get("following_count"),
                user.get("follower_count"),
                user.get("follow_status"),
                user.get("gender"),
                user.get("age"),
                user.get("ip_location"),
                user.get("uid"),
                user.get("douyin_id"),
                user.get("sec_uid"),
                user.get("avatar_url"),
                now
            ))
        
        self.cursor.executemany('''
            INSERT INTO users (
                anchor_nickname, user_nickname, action, message,
                gift_value, honor_level, team_level, following_count, follower_count,
                follow_status, gender, age, ip_location, uid, douyin_id, 
                sec_uid, avatar_url, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', data)
        self.conn.commit()

    def get_all_users(self):
        """
        获取所有用户数据。
        """
        self.cursor.execute("SELECT * FROM users ORDER BY timestamp DESC")
        return self.cursor.fetchall()

    def get_user_count(self):
        """
        获取用户总数。
        """
        self.cursor.execute("SELECT COUNT(*) FROM users")
        return self.cursor.fetchone()[0]


    def close(self):
        """
        关闭数据库连接。
        """
        self.conn.close()