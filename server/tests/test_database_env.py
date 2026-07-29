import pathlib
import sys
import unittest


class DatabaseEnvTest(unittest.TestCase):
    def test_loads_dotenv_from_server_directory(self):
        server_root = pathlib.Path(__file__).resolve().parents[1]
        if str(server_root) not in sys.path:
            sys.path.insert(0, str(server_root))

        from app.config import Settings

        settings = Settings()

        self.assertTrue(settings.database_url)
        self.assertTrue(settings.database_url.startswith("postgresql://"))


if __name__ == "__main__":
    unittest.main()
