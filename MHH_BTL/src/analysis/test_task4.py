# python -m src.analysis.test_task4
import unittest
import sys
import os
import time

# Setup path to import project modules
script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, '..', '..'))
sys.path.insert(0, project_root)

from src.parser.pnml_parser import parse_pnml
from src.analysis.Reachability_sym import run_symbolic_from_net
from src.analysis.deadlock_ilp import find_deadlock_ilp_bdd

PNML_DIR = project_root 

class TestTask4Deadlock(unittest.TestCase):

    def _run_test_on_file(self, filename: str, expect_deadlock: bool):
        pnml_path = os.path.join(PNML_DIR, filename)
        if not os.path.exists(pnml_path):
            print(f"\n[SKIPPED] File not found: {filename}")
            return None 

        print(f"\n--- Starting Test: {filename} ---")
        
        result = None
        symbolic_result = None
        net = None

        try:
            # Task 1: Parse
            net = parse_pnml(pnml_path)
            
            # Task 3: Get BDD reachable set (S)
            t_start_sym = time.time()
            
            symbolic_result = run_symbolic_from_net(net, 
                                                    partitioned=True,
                                                    cleanup=False,  # <--- Rất quan trọng
                                                    verbose=False,
                                                    do_count=True)
            
            t_end_sym = time.time()
            
            if symbolic_result.count < 0:
                 print(f"  [Task 3] SKIPPED state count (in {t_end_sym - t_start_sym:.4f}s)")
            else:
                 print(f"  [Task 3] Found {int(symbolic_result.count)} states (in {t_end_sym - t_start_sym:.4f}s)")

            # Task 4: Find deadlock
            result = find_deadlock_ilp_bdd(net, symbolic_result)
            
            # ==========================================================
            print(f"  [Task 4] Checked {result.checked_candidates_count} candidates (in {result.execution_time:.4f}s)")
            
            # print candidates checked
            if result.candidates_checked_list:
                print("  [Task 4] Candidates found (Dead Markings):")
                for i, candidate in enumerate(result.candidates_checked_list):
                    is_reachable = (result.found and candidate == result.deadlock_marking)
                    status = "-> Reachable deadlock" if is_reachable else "-> Not Reachable"
                    print(f"    {i+1}: {candidate} {status}")
            else:
                print("  [Task 4] No dead marking candidates were found by ILP.")
            # ==========================================================
            
            # assert based on expectation
            if expect_deadlock:
                self.assertTrue(result.found, f"ERROR: {filename} should have a deadlock but none was found")
                print(f"  [PASSED] Found Reachable Deadlock: {result.deadlock_marking}")
            else:
                self.assertFalse(result.found, f"ERROR: {filename} should not have a deadlock but one was found")
                print(f"  [PASSED] Not Found Reachable Deadlock.")
        
        finally:
            # Cleanup to free memory
            try:
                if symbolic_result:
                    del symbolic_result
                if net:
                    del net
            except Exception:
                pass
        
        return result

    # ===============================
    # Test Cases
    # ===============================

    def test_01_simple_net(self):
        result = self._run_test_on_file("test1.pnml", expect_deadlock=True)
        if result and result.found:
            marking = result.deadlock_marking
            self.assertEqual(marking.get('p1'), 0)
            self.assertEqual(marking.get('p2'), 1)

    def test_02_kitchen_sink_net(self):
        self._run_test_on_file("test7.pnml", expect_deadlock=True)

    def test_03_deadlock_net(self):
        result = self._run_test_on_file("deadlock.pnml", expect_deadlock=True)
        
        if result and result.found:
            marking = result.deadlock_marking
            is_classic_deadlock = (marking.get('P1_has_A') == 1 and 
                                   marking.get('P2_has_B') == 1)
            is_p1_done_deadlock = (marking.get('P1_done') == 1 and
                                   marking.get('P2_start') == 1 and
                                   marking.get('Res_A') == 0 and 
                                   marking.get('Res_B') == 0)
            is_p2_done_deadlock = (marking.get('P2_done') == 1 and
                                   marking.get('P1_start') == 1 and
                                   marking.get('Res_A') == 0 and 
                                   marking.get('Res_B') == 0)
            
            is_p1_done_p2_wait = (marking.get('P1_done') == 1 and
                                  marking.get('P2_has_B') == 1 and
                                  marking.get('Res_A') == 0)
            
            self.assertTrue(
                is_classic_deadlock or is_p1_done_deadlock or is_p2_done_deadlock or is_p1_done_p2_wait,
                f"Found deadlock state does not match any expected scenario: {marking}"
            )

    def test_04_mutex_net(self):
        self._run_test_on_file("mutex.pnml", expect_deadlock=False)

    def test_05_concurrency_net(self):
        result = self._run_test_on_file("concurrency.pnml", expect_deadlock=True)
        if result and result.found:
            marking = result.deadlock_marking
            self.assertEqual(marking.get('P_end'), 1)
            self.assertEqual(marking.get('P_start'), 0)

    def test_06_toggles_8(self):
        self._run_test_on_file("concurrent_toggles.pnml", expect_deadlock=False)

    def test_07_toggles_12(self):
        self._run_test_on_file("concurrent_toggles_net.pnml", expect_deadlock=False)
        
    #def test_08_toggles_20(self):
        #self._run_test_on_file("concurrent_toggles_20.pnml", expect_deadlock=False)
        
if __name__ == '__main__':
    unittest.main()