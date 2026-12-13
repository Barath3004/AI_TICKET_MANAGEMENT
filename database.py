
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise ValueError("DATABASE_URL is missing from .env")

    return psycopg2.connect(database_url)


def initialize_database():
    connection = get_connection()

    try:
        with connection:
            with connection.cursor() as cursor:

                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS tickets (
                        id SERIAL PRIMARY KEY,
                        ticket_id VARCHAR(30) UNIQUE NOT NULL,
                        customer_name VARCHAR(150) NOT NULL,
                        customer_email VARCHAR(255) NOT NULL,
                        subject VARCHAR(255) NOT NULL,
                        description TEXT NOT NULL,
                        category VARCHAR(50) NOT NULL,
                        status VARCHAR(30) NOT NULL DEFAULT 'Open'
                            CHECK (status IN (
                                'Open',
                                'In Progress',
                                'Pending',
                                'Resolved',
                                'Closed'
                            )),
                        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
                    );
                """)

                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS ticket_activity (
                        id SERIAL PRIMARY KEY,
                        ticket_id INTEGER NOT NULL
                            REFERENCES tickets(id),
                        old_status VARCHAR(30),
                        new_status VARCHAR(30) NOT NULL,
                        created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
                    );
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_tickets_ticket_id
                    ON tickets(ticket_id);
                """)

                cursor.execute("""
                    CREATE INDEX IF NOT EXISTS idx_tickets_customer_email
                    ON tickets(customer_email);
                """)

        print("Database tables initialized successfully!")

    finally:
        connection.close()


if __name__ == "__main__":
    initialize_database()
