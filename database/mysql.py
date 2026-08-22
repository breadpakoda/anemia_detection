import os

import mysql.connector
from mysql.connector import Error


MYSQL_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "localhost"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", "12345"),
    "database": os.getenv("MYSQL_DATABASE", "anemia"),
}

SERVER_CONFIG = {key: value for key, value in MYSQL_CONFIG.items() if key != "database"}


CREATE_USERS_TABLE = """
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""


def get_connection():
    return mysql.connector.connect(**MYSQL_CONFIG)


def ensure_schema() -> None:
    connection = mysql.connector.connect(**SERVER_CONFIG)
    try:
        cursor = connection.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{MYSQL_CONFIG['database']}`")
        cursor.close()
        connection.close()
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(CREATE_USERS_TABLE)
        connection.commit()
        cursor.close()
    finally:
        connection.close()


def find_user(user_id: str):
    connection = get_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT id, user_id, password_hash FROM users WHERE user_id = %s", (user_id,))
        user = cursor.fetchone()
        cursor.close()
        return user
    finally:
        connection.close()


def create_user(user_id: str, password_hash: str) -> None:
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "INSERT INTO users (user_id, password_hash) VALUES (%s, %s)",
            (user_id, password_hash),
        )
        connection.commit()
        cursor.close()
    finally:
        connection.close()
