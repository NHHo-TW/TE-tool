import unittest
import sys
from pathlib import Path

# Ensure src is in path for testing without install
sys.path.append(str(Path(__file__).parent.parent / "src"))

class TestImports(unittest.TestCase):
    def test_imports(self):
        try:
            from tetool.core import shmoo
            from tetool.core import vector
            from tetool.core import data_parser
            from tetool.core import map_processor
            from tetool.core import csv_handler
            from tetool.core import adc_extractor
            from tetool.utils import plot_generator
            from tetool.config import logging
        except ImportError as e:
            self.fail(f"Failed to import modules: {e}")

    def test_logger(self):
        from tetool.config.logging import setup_logger
        logger = setup_logger(name="TestLogger")
        self.assertIsNotNone(logger)

if __name__ == '__main__':
    unittest.main()
