import importlib
import os
import pathlib
import sys
import unittest


class DatabaseEnvTest(unittest.TestCase):
    def test_loads_dotenv_from_server_directory_when_run_from_repo_root(self):
        repo_root = pathlib.Path(__file__).resolve().parents[1]
        if str(repo_root) not in sys.path:
            sys.path.insert(0, str(repo_root))

        for module_name in ["app", "app.database"]:
            sys.modules.pop(module_name, None)

        os.chdir(repo_root)

        database_module = importlib.import_module("app.database")

        self.assertTrue(database_module.DATABASE_URL)
        self.assertIn("postgresql://", database_module.DATABASE_URL)


if __name__ == "__main__":
    unittest.main()
