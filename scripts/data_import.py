# data_import.py
"""
CSV to Database Import Module
==============================
Imports CSV files into the SQLite database with validation
and error handling.

Features:
- Batch processing for large files
- Data validation before import
- Error logging and reporting
- Transaction rollback on failures
- Progress tracking

Author: DataOps Team
Date: 2025-10-29
Version: 1.0
"""

import pandas as pd
import sqlite3
import logging
from datetime import datetime
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/data_import.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class DataImporter:
    """
    Handles importing CSV data into the database.
    
    This class provides safe, validated imports with:
    - Pre-import validation
    - Transaction management
    - Error handling and rollback
    - Import statistics and reporting
    """

    def __init__(self, db_path='data/dataops.db'):
        """
        Initialize the data importer.
        
        Args:
            db_path (str): Path to SQLite database
        """
        self.db_path = db_path
        self.conn = None
        self.import_stats = {
            'customers': {'attempted': 0, 'succeeded': 0, 'failed': 0},
            'products': {'attempted': 0, 'succeeded': 0, 'failed': 0},
            'transactions': {'attempted': 0, 'succeeded': 0, 'failed': 0},
            'sales': {'attempted': 0, 'succeeded': 0, 'failed': 0}
        }

        logger.info("="*70)
        logger.info("DATA IMPORT PROCESS STARTED")
        logger.info("="*70)

    def connect(self):
        """Establish database connection."""
        try:
            self.conn = sqlite3.connect(self.db_path)
            self.conn.execute("PRAGMA foreign_keys = ON")
            logger.info(f"✓ Connected to database: {self.db_path}")
            return True
        except sqlite3.Error as e:
            logger.error(f"✗ Database connection failed: {e}")
            return False

    def validate_csv_file(self, filepath, required_columns):
        """
        Validate CSV file before import.
        
        Args:
            filepath (str): Path to CSV file
            required_columns (list): List of required column names
            
        Returns:
            tuple: (is_valid, error_message)
        """
        # Check if file exists
        if not os.path.exists(filepath):
            return False, f"File not found: {filepath}"

        try:
            # Read CSV file
            df = pd.read_csv(filepath)

            # Check for required columns
            missing_columns = set(required_columns) - set(df.columns)
            if missing_columns:
                return False, f"Missing columns: {missing_columns}"

            # Check if file is empty
            if len(df) == 0:
                return False, "File is empty"

            logger.info(f"✓ Validation passed: {filepath} ({len(df)} rows)")
            return True, None

        except Exception as e:
            return False, f"Validation error: {str(e)}"

    def import_customers(self, csv_path='data/customers.csv'):
        """
        Import customer data from CSV.
        
        Args:
            csv_path (str): Path to customers CSV file
            
        Returns:
            int: Number of records successfully imported
        """
        logger.info("\n│ Importing Customers...")
        logger.info("└" + "─"*68)

        # Define required columns
        required_columns = [
            'customer_code', 'first_name', 'last_name',
            'email', 'country', 'registration_date', 'status'
        ]

        # Validate CSV
        is_valid, error = self.validate_csv_file(csv_path, required_columns)
        if not is_valid:
            logger.error(f"  ✗ Validation failed: {error}")
            return 0

        try:
            # Read CSV
            df = pd.read_csv(csv_path)
            self.import_stats['customers']['attempted'] = len(df)

            # Clean data
            df['registration_date'] = pd.to_datetime(
                df['registration_date']).dt.date

            # Filter out records with invalid data
            # Keep only valid email formats
            valid_mask = (
                df['email'].notna() &
                df['email'].str.contains('@', na=False) &
                df['email'].str.contains('.', na=False) &
                df['status'].isin(['active', 'inactive', 'suspended'])
            )

            clean_df = df[valid_mask].copy()
            invalid_df = df[~valid_mask].copy()

            if len(invalid_df) > 0:
                logger.warning(
                    f"  ⚠ Filtered out {len(invalid_df)} invalid records")
                # Save invalid records for review
                invalid_df.to_csv('data/customers_invalid.csv', index=False)
                logger.info(
                    f"  → Invalid records saved to customers_invalid.csv")

            # Import to database
            clean_df.to_sql(
                'customers',
                self.conn,
                if_exists='append',
                index=False,
                method='multi',
                chunksize=1000
            )

            self.import_stats['customers']['succeeded'] = len(clean_df)
            self.import_stats['customers']['failed'] = len(invalid_df)

            self.conn.commit()
            logger.info(f"  ✓ Imported {len(clean_df)} customers successfully")

            return len(clean_df)

        except Exception as e:
            self.conn.rollback()
            logger.error(f"  ✗ Import failed: {e}")
            return 0

    def import_products(self, csv_path='data/products.csv'):
        """
        Import product data from CSV.
        
        Args:
            csv_path (str): Path to products CSV file
            
        Returns:
            int: Number of records successfully imported
        """
        logger.info("\n│ Importing Products...")
        logger.info("└" + "─"*68)

        required_columns = [
            'product_code', 'product_name', 'category',
            'unit_price', 'stock_quantity', 'status'
        ]

        is_valid, error = self.validate_csv_file(csv_path, required_columns)
        if not is_valid:
            logger.error(f"  ✗ Validation failed: {error}")
            return 0

        try:
            df = pd.read_csv(csv_path)
            self.import_stats['products']['attempted'] = len(df)

            # Filter valid records (positive prices, valid status)
            valid_mask = (
                df['product_name'].notna() &
                (df['unit_price'] >= 0) &
                (df['stock_quantity'] >= 0) &
                df['status'].isin(
                    ['available', 'discontinued', 'out_of_stock'])
            )

            clean_df = df[valid_mask].copy()
            invalid_df = df[~valid_mask].copy()

            if len(invalid_df) > 0:
                logger.warning(
                    f"  ⚠ Filtered out {len(invalid_df)} invalid records")
                invalid_df.to_csv('data/products_invalid.csv', index=False)

            clean_df.to_sql(
                'products',
                self.conn,
                if_exists='append',
                index=False,
                method='multi',
                chunksize=1000
            )

            self.import_stats['products']['succeeded'] = len(clean_df)
            self.import_stats['products']['failed'] = len(invalid_df)

            self.conn.commit()
            logger.info(f"  ✓ Imported {len(clean_df)} products successfully")

            return len(clean_df)

        except Exception as e:
            self.conn.rollback()
            logger.error(f"  ✗ Import failed: {e}")
            return 0

    def import_transactions(self, csv_path='data/transactions.csv'):
        """
        Import transaction data from CSV.
        
        Args:
            csv_path (str): Path to transactions CSV file
            
        Returns:
            int: Number of records successfully imported
        """
        logger.info("\n│ Importing Transactions...")
        logger.info("└" + "─"*68)

        required_columns = [
            'transaction_code', 'customer_id', 'transaction_date',
            'transaction_amount', 'payment_method', 'status'
        ]

        is_valid, error = self.validate_csv_file(csv_path, required_columns)
        if not is_valid:
            logger.error(f"  ✗ Validation failed: {error}")
            return 0

        try:
            df = pd.read_csv(csv_path)
            self.import_stats['transactions']['attempted'] = len(df)

            # Clean data
            df['transaction_date'] = pd.to_datetime(
                df['transaction_date']).dt.date

            # Get valid customer IDs from database
            valid_customers = pd.read_sql(
                "SELECT customer_id FROM customers",
                self.conn
            )['customer_id'].tolist()

            # Filter valid records
            valid_mask = (
                df['transaction_date'].notna() &
                (df['transaction_amount'] >= 0) &
                df['customer_id'].isin(valid_customers) &
                df['status'].isin(
                    ['pending', 'completed', 'failed', 'refunded'])
            )

            clean_df = df[valid_mask].copy()
            invalid_df = df[~valid_mask].copy()

            if len(invalid_df) > 0:
                logger.warning(
                    f"  ⚠ Filtered out {len(invalid_df)} invalid records")
                invalid_df.to_csv('data/transactions_invalid.csv', index=False)

            clean_df.to_sql(
                'transactions',
                self.conn,
                if_exists='append',
                index=False,
                method='multi',
                chunksize=1000
            )

            self.import_stats['transactions']['succeeded'] = len(clean_df)
            self.import_stats['transactions']['failed'] = len(invalid_df)

            self.conn.commit()
            logger.info(
                f"  ✓ Imported {len(clean_df)} transactions successfully")

            return len(clean_df)

        except Exception as e:
            self.conn.rollback()
            logger.error(f"  ✗ Import failed: {e}")
            return 0

    def import_sales(self, csv_path='data/sales.csv'):
        """
        Import sales data from CSV.
        
        Args:
            csv_path (str): Path to sales CSV file
            
        Returns:
            int: Number of records successfully imported
        """
        logger.info("\n│ Importing Sales...")
        logger.info("└" + "─"*68)

        required_columns = [
            'transaction_id', 'product_id', 'quantity',
            'unit_price', 'discount_percent', 'total_amount'
        ]

        is_valid, error = self.validate_csv_file(csv_path, required_columns)
        if not is_valid:
            logger.error(f"  ✗ Validation failed: {error}")
            return 0

        try:
            df = pd.read_csv(csv_path)
            self.import_stats['sales']['attempted'] = len(df)

            # Get valid transaction and product IDs
            valid_transactions = pd.read_sql(
                "SELECT transaction_id FROM transactions",
                self.conn
            )['transaction_id'].tolist()

            valid_products = pd.read_sql(
                "SELECT product_id FROM products",
                self.conn
            )['product_id'].tolist()

            # Filter valid records
            valid_mask = (
                df['transaction_id'].isin(valid_transactions) &
                df['product_id'].isin(valid_products) &
                (df['quantity'] > 0) &
                (df['unit_price'] >= 0) &
                (df['total_amount'] >= 0)
            )

            clean_df = df[valid_mask].copy()
            invalid_df = df[~valid_mask].copy()

            if len(invalid_df) > 0:
                logger.warning(
                    f"  ⚠ Filtered out {len(invalid_df)} invalid records")
                invalid_df.to_csv('data/sales_invalid.csv', index=False)

            clean_df.to_sql(
                'sales',
                self.conn,
                if_exists='append',
                index=False,
                method='multi',
                chunksize=1000
            )

            self.import_stats['sales']['succeeded'] = len(clean_df)
            self.import_stats['sales']['failed'] = len(invalid_df)

            self.conn.commit()
            logger.info(
                f"  ✓ Imported {len(clean_df)} sales records successfully")

            return len(clean_df)

        except Exception as e:
            self.conn.rollback()
            logger.error(f"  ✗ Import failed: {e}")
            return 0

    def import_all(self):
        """
        Import all CSV files in sequence.
        
        Order matters due to foreign key constraints:
        1. Customers (no dependencies)
        2. Products (no dependencies)
        3. Transactions (depends on customers)
        4. Sales (depends on transactions and products)
        """
        logger.info("\nStarting full data import...")

        # Import in correct order
        self.import_customers()
        self.import_products()
        self.import_transactions()
        self.import_sales()

        # Print summary
        self.print_summary()

    def print_summary(self):
        """Print import statistics summary."""
        print("\n" + "="*70)
        print("DATA IMPORT SUMMARY")
        print("="*70)

        total_attempted = sum(s['attempted']
                              for s in self.import_stats.values())
        total_succeeded = sum(s['succeeded']
                              for s in self.import_stats.values())
        total_failed = sum(s['failed'] for s in self.import_stats.values())

        for table, stats in self.import_stats.items():
            print(f"\n{table.upper()}:")
            print(f"  Attempted:  {stats['attempted']:,}")
            print(f"  Succeeded:  {stats['succeeded']:,} ✓")
            print(f"  Failed:     {stats['failed']:,} ✗")
            if stats['attempted'] > 0:
                success_rate = (stats['succeeded'] / stats['attempted'] * 100)
                print(f"  Success:    {success_rate:.1f}%")

        print("\n" + "─"*70)
        print(f"TOTAL ATTEMPTED:  {total_attempted:,}")
        print(f"TOTAL SUCCEEDED:  {total_succeeded:,} ✓")
        print(f"TOTAL FAILED:     {total_failed:,} ✗")

        if total_attempted > 0:
            overall_success = (total_succeeded / total_attempted * 100)
            print(f"OVERALL SUCCESS:  {overall_success:.1f}%")

        print("="*70)

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            logger.info("\nDatabase connection closed")


def main():
    """Main execution function."""
    importer = DataImporter()

    try:
        # Connect to database
        if not importer.connect():
            raise Exception("Failed to connect to database")

        # Import all data
        importer.import_all()

        print("\n✅ Data import completed successfully!")

    except Exception as e:
        logger.error(f"Import process failed: {e}")
        print(f"\n❌ Error: {e}")

    finally:
        importer.close()


if __name__ == "__main__":
    main()
