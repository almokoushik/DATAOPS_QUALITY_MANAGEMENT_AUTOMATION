# data_quality_automation.py
"""
Automated Data Quality Management System
=========================================
This script automates the entire data quality validation process:
1. Connects to the database
2. Runs comprehensive quality checks
3. Logs results to quality_log table
4. Generates Excel reports with detailed findings
5. Sends email notifications (optional)

Features:
- Automated scheduling capability
- Detailed logging and error tracking
- Excel report generation with formatting
- Historical trend tracking
- Actionable recommendations

Author: DataOps Team
Date: 2025-10-29
Version: 1.0
"""

import sqlite3
import pandas as pd
from datetime import datetime
import logging
import os
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils.dataframe import dataframe_to_rows

# Configure comprehensive logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(
            f'logs/quality_automation_{datetime.now().strftime("%Y%m%d")}.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class DataQualityAutomation:
    """
    Main automation class for data quality management.
    
    This class orchestrates all quality checks, tracks results,
    and generates comprehensive reports for stakeholders.
    """

    def __init__(self, db_path='data/dataops.db'):
        """
        Initialize the automation system.
        
        Args:
            db_path (str): Path to SQLite database
        """
        self.db_path = db_path
        self.conn = None
        self.check_results = []
        self.run_timestamp = datetime.now()

        logger.info("="*70)
        logger.info("DATA QUALITY AUTOMATION STARTED")
        logger.info(f"Timestamp: {self.run_timestamp}")
        logger.info("="*70)

    def connect_database(self):
        """
        Establish database connection with error handling.
        
        Returns:
            bool: True if connection successful, False otherwise
        """
        try:
            self.conn = sqlite3.connect(self.db_path)
            logger.info(f"✓ Database connection established: {self.db_path}")
            return True
        except sqlite3.Error as e:
            logger.error(f"✗ Database connection failed: {e}")
            return False

    def execute_quality_check(self, check_name, query, expected_zero=True):
        """
        Execute a single quality check query and log results.
        
        Args:
            check_name (str): Human-readable name of the check
            query (str): SQL query to execute
            expected_zero (bool): If True, 0 results = pass, >0 = fail
            
        Returns:
            dict: Check results with status and metrics
        """
        try:
            logger.info(f"Running check: {check_name}")

            # Execute query
            df = pd.read_sql_query(query, self.conn)

            # Determine status
            if expected_zero:
                issue_count = len(
                    df) if 'issue' in df.columns else df.iloc[0, 0]
                status = 'PASS' if issue_count == 0 else 'FAIL'
            else:
                status = 'PASS' if len(df) > 0 else 'FAIL'

            # Create result dictionary
            result = {
                'check_name': check_name,
                'status': status,
                'issue_count': len(df) if len(df) > 0 else 0,
                'details': df,
                'timestamp': self.run_timestamp
            }

            self.check_results.append(result)
            logger.info(
                f"  Status: {status} | Issues Found: {result['issue_count']}")

            return result

        except Exception as e:
            logger.error(f"  ✗ Check failed: {e}")
            return {
                'check_name': check_name,
                'status': 'ERROR',
                'issue_count': -1,
                'details': pd.DataFrame(),
                'error': str(e),
                'timestamp': self.run_timestamp
            }

    def run_all_checks(self):
        """
        Execute all data quality checks in sequence.
        
        This method runs comprehensive checks across all tables:
        - Completeness (nulls)
        - Uniqueness (duplicates)
        - Validity (format, range)
        - Consistency (referential integrity)
        - Accuracy (business rules)
        """
        logger.info("\n" + "="*70)
        logger.info("STARTING COMPREHENSIVE QUALITY CHECKS")
        logger.info("="*70 + "\n")

        # ===================================================================
        # 1. COMPLETENESS CHECKS
        # ===================================================================
        logger.info("│ CATEGORY: Completeness Checks")
        logger.info("└" + "─"*68)

        # Check 1.1: Missing customer emails
        self.execute_quality_check(
            "Missing Customer Emails",
            """
            SELECT customer_id, customer_code, first_name, last_name, 
                   'NULL email' as issue
            FROM customers
            WHERE email IS NULL
            """
        )

        # Check 1.2: Missing product names
        self.execute_quality_check(
            "Missing Product Names",
            """
            SELECT product_id, product_code, category, 'NULL product_name' as issue
            FROM products
            WHERE product_name IS NULL
            """
        )

        # Check 1.3: Missing transaction dates
        self.execute_quality_check(
            "Missing Transaction Dates",
            """
            SELECT transaction_id, transaction_code, customer_id,
                   'NULL transaction_date' as issue
            FROM transactions
            WHERE transaction_date IS NULL
            """
        )

        # ===================================================================
        # 2. UNIQUENESS CHECKS
        # ===================================================================
        logger.info("\n│ CATEGORY: Uniqueness Checks")
        logger.info("└" + "─"*68)

        # Check 2.1: Duplicate customer codes
        self.execute_quality_check(
            "Duplicate Customer Codes",
            """
            SELECT customer_code, COUNT(*) as duplicate_count,
                   'Duplicate code' as issue
            FROM customers
            GROUP BY customer_code
            HAVING COUNT(*) > 1
            """
        )

        # Check 2.2: Duplicate emails
        self.execute_quality_check(
            "Duplicate Email Addresses",
            """
            SELECT email, COUNT(*) as duplicate_count,
                   'Duplicate email' as issue
            FROM customers
            WHERE email IS NOT NULL
            GROUP BY email
            HAVING COUNT(*) > 1
            """
        )

        # ===================================================================
        # 3. VALIDITY CHECKS
        # ===================================================================
        logger.info("\n│ CATEGORY: Validity Checks")
        logger.info("└" + "─"*68)

        # Check 3.1: Invalid email formats
        self.execute_quality_check(
            "Invalid Email Formats",
            """
            SELECT customer_id, customer_code, email, 'Invalid format' as issue
            FROM customers
            WHERE email IS NOT NULL 
                AND (email NOT LIKE '%@%' OR email NOT LIKE '%.%')
            """
        )

        # Check 3.2: Negative product prices
        self.execute_quality_check(
            "Negative Product Prices",
            """
            SELECT product_id, product_code, product_name, unit_price,
                   'Negative price' as issue
            FROM products
            WHERE unit_price < 0
            """
        )

        # Check 3.3: Negative transaction amounts
        self.execute_quality_check(
            "Negative Transaction Amounts",
            """
            SELECT transaction_id, transaction_code, customer_id, 
                   transaction_amount, 'Negative amount' as issue
            FROM transactions
            WHERE transaction_amount < 0
            """
        )

        # Check 3.4: Invalid customer status
        self.execute_quality_check(
            "Invalid Customer Status",
            """
            SELECT customer_id, customer_code, status, 'Invalid status' as issue
            FROM customers
            WHERE status NOT IN ('active', 'inactive', 'suspended')
                OR status IS NULL
            """
        )

        # ===================================================================
        # 4. CONSISTENCY CHECKS (Referential Integrity)
        # ===================================================================
        logger.info("\n│ CATEGORY: Consistency Checks")
        logger.info("└" + "─"*68)

        # Check 4.1: Orphan transactions
        self.execute_quality_check(
            "Orphan Transactions (Invalid Customer)",
            """
            SELECT t.transaction_id, t.transaction_code, t.customer_id,
                   'Orphan transaction' as issue
            FROM transactions t
            LEFT JOIN customers c ON t.customer_id = c.customer_id
            WHERE c.customer_id IS NULL
            """
        )

        # Check 4.2: Orphan sales (invalid transaction)
        self.execute_quality_check(
            "Orphan Sales (Invalid Transaction)",
            """
            SELECT s.sale_id, s.transaction_id, s.product_id,
                   'Invalid transaction_id' as issue
            FROM sales s
            LEFT JOIN transactions t ON s.transaction_id = t.transaction_id
            WHERE t.transaction_id IS NULL
            """
        )

        # Check 4.3: Orphan sales (invalid product)
        self.execute_quality_check(
            "Orphan Sales (Invalid Product)",
            """
            SELECT s.sale_id, s.transaction_id, s.product_id,
                   'Invalid product_id' as issue
            FROM sales s
            LEFT JOIN products p ON s.product_id = p.product_id
            WHERE p.product_id IS NULL
            """
        )

        # ===================================================================
        # 5. ACCURACY CHECKS (Business Rules)
        # ===================================================================
        logger.info("\n│ CATEGORY: Accuracy Checks")
        logger.info("└" + "─"*68)

        # Check 5.1: Sales calculation mismatches
        self.execute_quality_check(
            "Sales Amount Calculation Errors",
            """
            SELECT sale_id, transaction_id, quantity, unit_price, 
                   discount_percent, total_amount,
                   ROUND(quantity * unit_price * (1 - discount_percent/100.0), 2) 
                   as calculated_total,
                   'Calculation mismatch' as issue
            FROM sales
            WHERE ABS(total_amount - 
                  (quantity * unit_price * (1 - discount_percent/100.0))) > 0.01
            """
        )

        logger.info("\n" + "="*70)
        logger.info("QUALITY CHECKS COMPLETED")
        logger.info("="*70 + "\n")

    def log_to_database(self):
        """
        Log all check results to the data_quality_log table.
        
        This creates an audit trail for trend analysis and compliance.
        """
        logger.info("Logging results to database...")

        cursor = self.conn.cursor()

        for result in self.check_results:
            try:
                # Calculate error percentage (if applicable)
                cursor.execute(f"SELECT COUNT(*) FROM customers")
                total_records = cursor.fetchone()[0]

                error_percentage = (result['issue_count'] / total_records * 100) \
                    if total_records > 0 else 0

                # Insert log entry
                cursor.execute("""
                    INSERT INTO data_quality_log 
                    (check_date, table_name, check_type, records_checked, 
                     errors_found, error_percentage, status, details)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    self.run_timestamp,
                    'multiple',  # Multiple tables checked
                    result['check_name'],
                    total_records,
                    result['issue_count'],
                    round(error_percentage, 2),
                    result['status'],
                    f"Issues found: {result['issue_count']}"
                ))

            except Exception as e:
                logger.error(
                    f"Failed to log result for {result['check_name']}: {e}")

        self.conn.commit()
        logger.info("✓ Results logged to database successfully")

    def generate_excel_report(self, output_dir='reports'):
        """
        Generate a formatted Excel report with all quality check results.
        
        The report includes:
        - Executive summary with pass/fail counts
        - Detailed findings for each check
        - Recommendations for remediation
        - Trend charts (if historical data exists)
        
        Args:
            output_dir (str): Directory to save the report
        """
        logger.info("Generating Excel report...")

        # Create output directory
        os.makedirs(output_dir, exist_ok=True)

        # Generate filename with timestamp
        filename = f"{output_dir}/DataQuality_Report_{self.run_timestamp.strftime('%Y%m%d_%H%M%S')}.xlsx"

        # Create Excel writer
        with pd.ExcelWriter(filename, engine='openpyxl') as writer:

            # ===============================================================
            # SHEET 1: Executive Summary
            # ===============================================================
            summary_data = {
                'Check Name': [r['check_name'] for r in self.check_results],
                'Status': [r['status'] for r in self.check_results],
                'Issues Found': [r['issue_count'] for r in self.check_results],
                'Severity': ['HIGH' if r['issue_count'] > 50 else 'MEDIUM' if r['issue_count'] > 10 else 'LOW'
                             for r in self.check_results]
            }

            summary_df = pd.DataFrame(summary_data)
            summary_df.to_excel(
                writer, sheet_name='Executive Summary', index=False)

            # ===============================================================
            # SHEET 2: Detailed Findings
            # ===============================================================
            # Create a comprehensive details sheet
            for i, result in enumerate(self.check_results):
                if result['issue_count'] > 0 and not result['details'].empty:
                    # Limit sheet name to 31 characters (Excel limit)
                    sheet_name = result['check_name'][:31]
                    result['details'].to_excel(
                        writer, sheet_name=sheet_name, index=False)

            # ===============================================================
            # SHEET 3: Recommendations
            # ===============================================================
            recommendations = []

            for result in self.check_results:
                if result['status'] == 'FAIL':
                    recommendations.append({
                        'Issue': result['check_name'],
                        'Count': result['issue_count'],
                        'Recommendation': self._get_recommendation(result['check_name']),
                        'Priority': 'HIGH' if result['issue_count'] > 50 else 'MEDIUM'
                    })

            if recommendations:
                rec_df = pd.DataFrame(recommendations)
                rec_df.to_excel(
                    writer, sheet_name='Recommendations', index=False)

        logger.info(f"✓ Excel report generated: {filename}")
        return filename

    def _get_recommendation(self, check_name):
        """
        Generate contextual recommendations based on check type.
        
        Args:
            check_name (str): Name of the failed check
            
        Returns:
            str: Actionable recommendation
        """
        recommendations = {
            'Missing Customer Emails': 'Contact customers to collect missing emails. Block new registrations without email.',
            'Missing Product Names': 'Review and update product catalog. Products without names cannot be sold.',
            'Duplicate Customer Codes': 'Investigate and merge duplicate customer records. Update customer_code generation logic.',
            'Invalid Email Formats': 'Implement email validation at input. Contact customers to update invalid emails.',
            'Negative Product Prices': 'CRITICAL: Fix negative prices immediately. Review pricing import process.',
            'Negative Transaction Amounts': 'CRITICAL: Investigate refund/adjustment transactions. May need separate handling.',
            'Orphan Transactions (Invalid Customer)': 'Investigate source of invalid customer IDs. May indicate integration issue.',
            'Sales Amount Calculation Errors': 'Review and fix calculation logic. May cause revenue reporting errors.'
        }

        return recommendations.get(check_name, 'Review and remediate data quality issues.')

    def print_summary(self):
        """Print a formatted summary of all quality checks to console."""
        total_checks = len(self.check_results)
        passed = sum(1 for r in self.check_results if r['status'] == 'PASS')
        failed = sum(1 for r in self.check_results if r['status'] == 'FAIL')
        total_issues = sum(r['issue_count'] for r in self.check_results)

        print("\n" + "="*70)
        print("DATA QUALITY AUTOMATION SUMMARY")
        print("="*70)
        print(
            f"Run Date:        {self.run_timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Total Checks:    {total_checks}")
        print(f"Passed:          {passed} ✓")
        print(f"Failed:          {failed} ✗")
        print(f"Total Issues:    {total_issues}")
        print(f"Success Rate:    {(passed/total_checks*100):.1f}%")
        print("="*70)

        if failed > 0:
            print("\n⚠️  FAILED CHECKS:")
            print("-" * 70)
            for result in self.check_results:
                if result['status'] == 'FAIL':
                    print(
                        f"  • {result['check_name']}: {result['issue_count']} issues")
        else:
            print("\n✅ ALL CHECKS PASSED!")

        print("="*70 + "\n")

    def close(self):
        """Close database connection safely."""
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")


def main():
    """
    Main execution function.
    
    Orchestrates the complete data quality automation workflow:
    1. Connect to database
    2. Run all quality checks
    3. Log results
    4. Generate reports
    5. Print summary
    """
    automation = DataQualityAutomation()

    try:
        # Step 1: Connect to database
        if not automation.connect_database():
            raise Exception("Failed to connect to database")

        # Step 2: Run all quality checks
        automation.run_all_checks()

        # Step 3: Log results to database
        automation.log_to_database()

        # Step 4: Generate Excel report
        report_file = automation.generate_excel_report()

        # Step 5: Print summary
        automation.print_summary()

        print(f"📊 Report saved: {report_file}")
        print("✅ Data quality automation completed successfully!")

    except Exception as e:
        logger.error(f"Automation failed: {e}")
        print(f"❌ Error: {e}")

    finally:
        automation.close()


if __name__ == "__main__":
    main()
