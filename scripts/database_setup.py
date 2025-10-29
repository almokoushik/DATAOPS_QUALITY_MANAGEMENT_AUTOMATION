# database_setup.py
"""
Database Setup and Schema Creation Module
==========================================
This script initializes the database schema for the DataOps Quality Management System.
It creates all necessary tables with proper constraints, indexes, and relationships.

Author: DataOps Team
Date: 2025-10-29
Version: 1.0
"""

import sqlite3
from datetime import datetime
import logging

# Configure logging to track database operations
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/database_setup.log'),
        logging.StreamHandler()
    ]
)


class DatabaseSetup:
    """
    Handles database initialization and schema creation.
    
    This class creates the core tables needed for the DataOps system:
    - customers: Master customer information
    - products: Product catalog
    - transactions: Transaction records
    - sales: Sales data linked to transactions
    - data_quality_log: Tracks quality check results
    """

    def __init__(self, db_path='data/dataops.db'):
        """
        Initialize database connection.
        
        Args:
            db_path (str): Path to SQLite database file
        """
        self.db_path = db_path
        self.conn = None
        logging.info(f"Initializing database at {db_path}")

    def connect(self):
        """
        Establish database connection with foreign key support enabled.
        Foreign keys ensure referential integrity between tables.
        """
        try:
            self.conn = sqlite3.connect(self.db_path)
            # Enable foreign key constraints (critical for data integrity)
            self.conn.execute("PRAGMA foreign_keys = ON")
            logging.info("Database connection established successfully")
            return self.conn
        except sqlite3.Error as e:
            logging.error(f"Database connection failed: {e}")
            raise

    def create_tables(self):
        """
        Create all required tables with proper constraints and indexes.
        
        Each table includes:
        - Primary keys for unique identification
        - Foreign keys for referential integrity
        - Check constraints for data validation
        - Indexes for query performance
        """
        cursor = self.conn.cursor()

        # =================================================================
        # CUSTOMERS TABLE
        # Stores master customer information
        # =================================================================
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS customers (
                customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_code VARCHAR(50) UNIQUE NOT NULL,
                first_name VARCHAR(100) NOT NULL,
                last_name VARCHAR(100) NOT NULL,
                email VARCHAR(255) UNIQUE NOT NULL,
                phone VARCHAR(20),
                country VARCHAR(100),
                registration_date DATE NOT NULL,
                status VARCHAR(20) DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                
                -- Data validation constraints
                CHECK (status IN ('active', 'inactive', 'suspended')),
                CHECK (email LIKE '%@%.%')
            )
        """)
        logging.info("Created customers table")

        # =================================================================
        # PRODUCTS TABLE
        # Product catalog with pricing and category information
        # =================================================================
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                product_id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_code VARCHAR(50) UNIQUE NOT NULL,
                product_name VARCHAR(255) NOT NULL,
                category VARCHAR(100) NOT NULL,
                unit_price DECIMAL(10, 2) NOT NULL,
                stock_quantity INTEGER DEFAULT 0,
                status VARCHAR(20) DEFAULT 'available',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                
                -- Business rule constraints
                CHECK (unit_price >= 0),
                CHECK (stock_quantity >= 0),
                CHECK (status IN ('available', 'discontinued', 'out_of_stock'))
            )
        """)
        logging.info("Created products table")

        # =================================================================
        # TRANSACTIONS TABLE
        # Records all customer transactions
        # =================================================================
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_code VARCHAR(50) UNIQUE NOT NULL,
                customer_id INTEGER NOT NULL,
                transaction_date DATE NOT NULL,
                transaction_amount DECIMAL(12, 2) NOT NULL,
                payment_method VARCHAR(50),
                status VARCHAR(20) DEFAULT 'completed',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                
                -- Foreign key ensures customer exists
                FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
                    ON DELETE RESTRICT
                    ON UPDATE CASCADE,
                
                -- Business validation
                CHECK (transaction_amount >= 0),
                CHECK (status IN ('pending', 'completed', 'failed', 'refunded'))
            )
        """)
        logging.info("Created transactions table")

        # =================================================================
        # SALES TABLE
        # Detailed sales line items for each transaction
        # =================================================================
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sales (
                sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price DECIMAL(10, 2) NOT NULL,
                discount_percent DECIMAL(5, 2) DEFAULT 0,
                total_amount DECIMAL(12, 2) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                
                -- Foreign keys for referential integrity
                FOREIGN KEY (transaction_id) REFERENCES transactions(transaction_id)
                    ON DELETE CASCADE
                    ON UPDATE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(product_id)
                    ON DELETE RESTRICT
                    ON UPDATE CASCADE,
                
                -- Data validation
                CHECK (quantity > 0),
                CHECK (unit_price >= 0),
                CHECK (discount_percent >= 0 AND discount_percent <= 100),
                CHECK (total_amount >= 0)
            )
        """)
        logging.info("Created sales table")

        # =================================================================
        # DATA QUALITY LOG TABLE
        # Tracks all data quality check results over time
        # =================================================================
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS data_quality_log (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                check_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                table_name VARCHAR(100) NOT NULL,
                check_type VARCHAR(100) NOT NULL,
                records_checked INTEGER,
                errors_found INTEGER,
                error_percentage DECIMAL(5, 2),
                status VARCHAR(20),
                details TEXT,
                
                -- Quality metrics validation
                CHECK (records_checked >= 0),
                CHECK (errors_found >= 0),
                CHECK (error_percentage >= 0 AND error_percentage <= 100),
                CHECK (status IN ('pass', 'fail', 'warning'))
            )
        """)
        logging.info("Created data_quality_log table")

        # =================================================================
        # CREATE INDEXES FOR PERFORMANCE
        # Indexes speed up queries on frequently searched columns
        # =================================================================

        # Customer indexes
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_customer_email ON customers(email)")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_customer_status ON customers(status)")

        # Transaction indexes
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_transaction_date ON transactions(transaction_date)")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_transaction_customer ON transactions(customer_id)")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_transaction_status ON transactions(status)")

        # Sales indexes
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_sales_transaction ON sales(transaction_id)")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_sales_product ON sales(product_id)")

        # Quality log indexes
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_quality_date ON data_quality_log(check_date)")
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_quality_table ON data_quality_log(table_name)")

        logging.info("Created all indexes successfully")

        self.conn.commit()
        logging.info("All tables and indexes created successfully")

    def close(self):
        """Close database connection safely."""
        if self.conn:
            self.conn.close()
            logging.info("Database connection closed")


def main():
    """
    Main execution function.
    Initializes database and creates all required tables.
    """
    try:
        # Initialize database setup
        db_setup = DatabaseSetup()

        # Connect to database
        db_setup.connect()

        # Create all tables and indexes
        db_setup.create_tables()

        print("✅ Database setup completed successfully!")
        print(f"📁 Database created at: {db_setup.db_path}")

    except Exception as e:
        logging.error(f"Database setup failed: {e}")
        print(f"❌ Error: {e}")

    finally:
        # Always close connection
        db_setup.close()


if __name__ == "__main__":
    main()
