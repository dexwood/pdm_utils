import unittest
from unittest.mock import Mock

import sqlalchemy

from pdm_utils.pipelines import find_domains


class TestFindDomainsTransactionErrors(unittest.TestCase):
    def test_domain_insert_binds_percent_and_quote_characters(self):
        engine = sqlalchemy.create_engine("sqlite:///:memory:")
        with engine.begin() as connection:
            connection.execute(sqlalchemy.text(
                "CREATE TABLE domain ("
                "HitID TEXT, DomainID TEXT, Name TEXT, Description TEXT)"
            ))
        connection = engine.connect()
        description = "Approximately 2% of the protein's sequence"
        statement = find_domains.insert_domain_statement({
            "HitID": "gnl|CDD|238020",
            "DomainID": "cd00063",
            "Name": "FN3",
            "Description": description,
        })

        failed = find_domains.execute_transaction(connection, [statement])

        row = connection.execute(sqlalchemy.text(
            "SELECT HitID, DomainID, Name, Description FROM domain"
        )).fetchone()
        self.assertFalse(failed)
        self.assertEqual(row, (
            "gnl|CDD|238020",
            "cd00063",
            "FN3",
            description,
        ))
        connection.close()
        engine.dispose()

    def test_statement_error_logs_context_and_rolls_back(self):
        connection = Mock()
        transaction = connection.begin.return_value
        statement = "UPDATE gene SET DomainStatus = 1"
        connection.execute.side_effect = TypeError("unexpected statement")

        with self.assertLogs(find_domains.logger, level="ERROR") as logs:
            failed = find_domains.execute_transaction(connection, [statement])

        self.assertTrue(failed)
        self.assertIn("Statement 1/1 failed", logs.output[0])
        self.assertIn("TypeError: unexpected statement", logs.output[0])
        self.assertIn(statement, logs.output[0])
        transaction.rollback.assert_called_once_with()
        transaction.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
