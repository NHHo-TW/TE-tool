import unittest
import os
import sys
from pathlib import Path
import tempfile
import shutil

# Ensure src is in path
sys.path.append(str(Path(__file__).parent.parent / "src"))

from tetool.core.data_parser import ND4Cap
from tetool.config.logging import setup_logger

class TestParserRobustness(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.logger = setup_logger(name="TestLogger", level="DEBUG")

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def test_noisy_log_parsing(self):
        # Create a mock log file with mixed valid data and noise
        log_content = """

ADVANTEST DataLog: 2023/01/01 10:00:00 *
Wafer Name = TEST_WAFER ( 1 )
DUT X Y
1 10 20

DUT : 1
Category 1 DUT 1

********** [Test 100] "TestItem1" ********** ] FT PASS
DUT   1 PASS
********** [Test 101] "TestItem2" **********
TestID   Result  Val     Unit   LL   HL   DUT
101      FAIL    1.5     V      2.0  1.0  DUT 1
Garbage Line That Should Be Ignored
********** [Test 102] "TestItem3" ********** ] FT PASS
DUT   1 PASS
        """
        
        log_file_path = os.path.join(self.test_dir, "test.log")
        with open(log_file_path, "w") as f:
            f.write(log_content)
            
        # Initialize parser
        parser = ND4Cap(
            logger=self.logger,
            cover_enable=True,
            path_in=self.test_dir,
            path_out=self.test_dir,
            log_file="test.log",
            csv_file="test.csv"
        )
        
        # Run collection - should not crash
        try:
            parser.collectData()
        except Exception as e:
            self.fail(f"collectData crashed with noise: {e}")
            
        # Check if valid data was collected
        # We expect 3 tests. 
        # Test 100: PASS (0)
        # Test 101: FAIL (1.5) -> Note: Unit parsing might need checking
        # Test 102: PASS (0)
        
        # Checking internal structures (this depends on implementation details)
        # keys in res are usually "Sample_TestID"
        # Sample is 1 (from Wafer Name line)
        
        # Keys might be "1_100", "1_101", "1_102"
        # Or if cover_enable is True, it uses X/Y coordinates to find sample index.
        # WAFER Name line gave sample 1.
        # DUT line gave X 10 Y 20.
        # Multi_site[1] = [..., 1, ...] (Sample index at index 2)
        
        # Let's verify valid data was extracted
        print("Collected Results Keys:", parser.res.keys())
        
        # Verify valid items exist
        self.assertTrue(any("100" in k for k in parser.res.keys()), "Test 100 not found")
        self.assertTrue(any("101" in k for k in parser.res.keys()), "Test 101 not found")

        # parser.write_csv() # Optional, just to check meaningful crash

if __name__ == '__main__':
    unittest.main()
