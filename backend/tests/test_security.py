import unittest
from unittest.mock import patch, MagicMock
import sys
import os

# Add backend to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from services import db_service

class TestSecurity(unittest.TestCase):
    def test_valid_identifier(self):
        # Valid cases
        self.assertTrue(db_service.valid_identifier("users"))
        self.assertTrue(db_service.valid_identifier("user_data"))
        self.assertTrue(db_service.valid_identifier("table123"))
        
        # Invalid cases
        self.assertFalse(db_service.valid_identifier("users; DROP TABLE users"))
        self.assertFalse(db_service.valid_identifier("users--"))
        self.assertFalse(db_service.valid_identifier("users ")) # space
        self.assertFalse(db_service.valid_identifier(""))
        self.assertFalse(db_service.valid_identifier(None))
        self.assertFalse(db_service.valid_identifier("table-name")) # hyphen not allowed in strict regex

    @patch('services.db_service.get_db_connection')
    def test_fetch_rows_sql_injection_prevention(self, mock_get_conn):
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_get_conn.return_value = mock_conn

        # Test with valid inputs
        db_service.fetch_rows_for_analysis("mydb", "mytable", limit=10)
        
        # Check that the query was constructed correctly
        # We expect: SELECT * FROM `mydb`.`mytable` LIMIT 10;
        # And no params since no date filter
        args, _ = mock_cursor.execute.call_args
        sql = args[0]
        self.assertIn("SELECT * FROM `mydb`.`mytable`", sql)
        self.assertIn("LIMIT 10", sql)

    def test_fetch_rows_invalid_identifiers(self):
        with self.assertRaises(ValueError):
            db_service.fetch_rows_for_analysis("mydb; DROP TABLE", "mytable")
            
        with self.assertRaises(ValueError):
            db_service.fetch_rows_for_analysis("mydb", "my table")

if __name__ == '__main__':
    unittest.main()
