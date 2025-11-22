import unittest
import sys
import os
import time
from typing import Dict, Optional # Thêm Optional

# --- Thiết lập đường dẫn ---
script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, '..', '..'))
sys.path.insert(0, project_root)

# --- Imports các module của dự án ---
from src.parser.pnml_parser import parse_pnml
from src.analysis.Reachability_sym import run_symbolic_from_net, SymbolicResult
from src.analysis.optimization_ilp import find_optimal_marking, OptimizationResult
from src.models.petri_net import PetriNet # Cần import PetriNet

# Thư mục chứa các file PNML test
PNML_DIR = project_root

class TestTask5Optimization(unittest.TestCase):
    """
    Bộ test tích hợp cho Task 5: Tối ưu hóa trên tập khả đạt.
    
    Thuật toán này kết hợp:
    1. Task 3 (BDD) để có tập trạng thái khả đạt S.
    2. Task 4 (ILP) để tìm kiếm lời giải tối ưu.
    """

    def _run_test(self, 
                  filename: str, 
                  objective_c: Dict[str, int], 
                  expect_found: bool, 
                  expected_value: float = 0.0,
                  expected_marking: Optional[Dict[str, int]] = None):
        """
        Hàm helper để chạy một kịch bản test Task 5 hoàn chỉnh.

        Args:
            filename: Tên file .pnml (ví dụ: "mutex.pnml").
            objective_c: Vector chi phí (hàm mục tiêu), ví dụ: {'p1': 10, 'p2': 5}.
            expect_found: Chúng ta có mong đợi tìm thấy một lời giải không (True/False).
            expected_value: Giá trị tối ưu (objective value) chúng ta mong đợi.
            expected_marking: (Tùy chọn) Một phần của marking tối ưu mà ta mong đợi.
        """
        pnml_path = os.path.join(PNML_DIR, filename)
        if not os.path.exists(pnml_path):
            print(f"\n[SKIPPED] Bỏ qua: Không tìm thấy file: {filename}")
            return None

        print(f"\n--- Bắt đầu Test Tối ưu hóa: {filename} ---")
        print(f"  Hàm mục tiêu (c): {objective_c}")

        net: Optional[PetriNet] = None
        symbolic_result: Optional[SymbolicResult] = None
        result: Optional[OptimizationResult] = None
        
        try:
            # --- Task 1: Đọc file PNML ---
            net = parse_pnml(pnml_path)
            print(f"  [Task 1] Parse file PNML thành công.")

            # --- Task 3: Tính tập khả đạt BDD (S) ---
            # cleanup=False để giữ BDD 'enc' lại cho Task 5
            symbolic_result = run_symbolic_from_net(net,
                                                    partitioned=True,
                                                    cleanup=False, 
                                                    verbose=False,
                                                    do_count=False) # Không cần đếm, chỉ cần BDD
            
            print(f"  [Task 3] Tính toán BDD S (tập khả đạt) thành công.")
            self.assertIsNotNone(symbolic_result.enc, "BDD Encoding (enc) không được là None")

            # --- Task 5: Chạy thuật toán Tối ưu hóa ---
            t_start_opt = time.time()
            result = find_optimal_marking(net, symbolic_result, objective_c)
            t_end_opt = time.time()
            
            print(f"  [Task 5] Đã kiểm tra {result.checked_candidates_count} ứng cử viên (trong {t_end_opt - t_start_opt:.4f}s)")

            # --- Kiểm tra kết quả ---
            if expect_found:
                self.assertTrue(result.found, f"LỖI: {filename} đáng lẽ phải tìm thấy lời giải tối ưu!")
                self.assertIsNotNone(result.optimal_marking)
                self.assertAlmostEqual(result.optimal_value, expected_value, places=5)
                print(f"  [PASSED] Tìm thấy giá trị tối ưu: {result.optimal_value} (Mong đợi: {expected_value})")
                
                # Kiểm tra marking nếu được cung cấp
                if expected_marking:
                    for place_name, token_val in expected_marking.items():
                        self.assertEqual(
                            result.optimal_marking.get(place_name, 0),
                            token_val,
                            f"LỖI: Place {place_name} trong marking tối ưu đáng lẽ là {token_val}"
                        )
                    print(f"  [PASSED] Marking tối ưu chứa {expected_marking}")

            else:
                self.assertFalse(result.found, f"LỖI: {filename} đáng lẽ KHÔNG tìm thấy lời giải nào!")
                print(f"  [PASSED] Không tìm thấy lời giải (đúng như mong đợi).")
                
        finally:
            # Dọn dẹp bộ nhớ BDD 
            try:
                if symbolic_result and symbolic_result.enc:
                    # Xóa các BDD lớn
                    symbolic_result.enc.bdd.collect_garbage()
                    del symbolic_result
                if net:
                    del net
            except Exception as e:
                print(f"Lỗi khi dọn dẹp: {e}")
        
        return result

    # ===============================
    # TEST CASES
    # ===============================

    def test_01_mutex_tradeoff(self):
        """
        Kịch bản Chuẩn (Trade-off) trên 'mutex.pnml'.
        Tập khả đạt S = {M0, M1, M2}
        - M0 = (P1_wait=1, P2_wait=1, Resource_free=1)
        - M1 = (P1_use=1, P2_wait=1, Resource_free=0)
        - M2 = (P2_use=1, P1_wait=1, Resource_free=0)
        
        Hàm mục tiêu: max(10 * P1_use + 20 * P2_use)
        - Giá trị M0 = 10*0 + 20*0 = 0
        - Giá trị M1 = 10*1 + 20*0 = 10
        - Giá trị M2 = 10*0 + 20*1 = 20
        
        ILP sẽ tìm ứng cử viên "ảo" (P1_use=1, P2_use=1) (value=30) đầu tiên.
        Thuật toán phải "cắt" nó đi và tìm ra M2 là tốt nhất.
        """
        objective_c = {'P1_use': 10, 'P2_use': 20}
        expected_marking = {'P1_use': 0, 'P2_use': 1, 'P1_wait': 1}
        
        self._run_test("mutex.pnml", 
                       objective_c, 
                       expect_found=True, 
                       expected_value=20.0,
                       expected_marking=expected_marking)

    def test_02_mutex_trivial_optimal(self):
        """
        Kịch bản Tầm thường (Trivial) trên 'mutex.pnml'.
        Hàm mục tiêu: max(10 * P1_wait + 5 * P2_wait)
        - Giá trị M0 = 10*1 + 5*1 = 15
        - Giá trị M1 = 10*0 + 5*1 = 5
        - Giá trị M2 = 10*1 + 5*0 = 10
        
        Lời giải tối ưu toàn cục (P1_wait=1, P2_wait=1) chính là M0.
        Thuật toán nên tìm thấy ngay ở lần lặp đầu tiên.
        """
        objective_c = {'P1_wait': 10, 'P2_wait': 5}
        expected_marking = {'P1_wait': 1, 'P2_wait': 1, 'Resource_free': 1}
        
        self._run_test("mutex.pnml", 
                       objective_c, 
                       expect_found=True, 
                       expected_value=15.0,
                       expected_marking=expected_marking)

    def test_03_mutex_negative_weights(self):
        """
        Kịch bản Trọng số Âm trên 'mutex.pnml'.
        Hàm mục tiêu: max(10 * P1_use - 5 * P2_use)
        - Giá trị M0 = 10*0 - 5*0 = 0
        - Giá trị M1 = 10*1 - 5*0 = 10
        - Giá trị M2 = 10*0 - 5*1 = -5
        
        Lời giải tối ưu là M1.
        """
        objective_c = {'P1_use': 10, 'P2_use': -5}
        expected_marking = {'P1_use': 1, 'P2_wait': 1}
        
        self._run_test("mutex.pnml", 
                       objective_c, 
                       expect_found=True, 
                       expected_value=10.0,
                       expected_marking=expected_marking)

    def test_04_concurrency_find_end(self):
        """
        Kịch bản tìm trạng thái cuối trên 'concurrency.pnml'.
        Hàm mục tiêu: max(100 * P_end)
        Trạng thái cuối (P_end=1) rõ ràng là tối ưu.
        """
        objective_c = {'P_end': 100, 'P_A_done': 10, 'P_B_done': 10}
        expected_marking = {'P_end': 1}
        
        self._run_test("concurrency.pnml", 
                       objective_c, 
                       expect_found=True, 
                       expected_value=100.0,
                       expected_marking=expected_marking)

    def test_05_concurrency_find_intermediate(self):
        """
        Kịch bản tìm trạng thái trung gian trên 'concurrency.pnml'.
        Hàm mục tiêu: max(5 * P_A_done + 10 * P_B_done + 1 * P_end)
        - Trạng thái M_join (P_A_done=1, P_B_done=1) -> value = 5*1 + 10*1 + 1*0 = 15
        - Trạng thái M_end (P_end=1) -> value = 5*0 + 10*0 + 1*1 = 1
        
        Lời giải tối ưu là trạng thái *trước khi* join.
        """
        objective_c = {'P_A_done': 5, 'P_B_done': 10, 'P_end': 1}
        expected_marking = {'P_A_done': 1, 'P_B_done': 1}
        
        self._run_test("concurrency.pnml", 
                       objective_c, 
                       expect_found=True, 
                       expected_value=15.0,
                       expected_marking=expected_marking)

    def test_06_deadlock_net_is_optimal(self):
        """
        Kịch bản trên 'deadlock.pnml'.
        Hàm mục tiêu: max(10 * P1_has_A + 10 * P2_has_B)
        - Trạng thái deadlock kinh điển (P1_has_A=1, P2_has_B=1) có value = 20.
        - Các trạng thái "done" (P1_done=1) có value = 0.
        Trạng thái deadlock chính là trạng thái tối ưu.
        """
        objective_c = {'P1_has_A': 10, 'P2_has_B': 10, 'P1_done': 1, 'P2_done': 1}
        expected_marking = {'P1_has_A': 1, 'P2_has_B': 1}
        
        self._run_test("deadlock.pnml", 
                       objective_c, 
                       expect_found=True, 
                       expected_value=20.0,
                       expected_marking=expected_marking)

    def test_07_toggles_net_optimal(self):
        """
        Kịch bản mạng lớn 'concurrent_toggles.pnml' (8 toggles, 256 trạng thái).
        Tất cả 256 trạng thái đều khả đạt.
        Hàm mục tiêu: max(10*p0_on + 5*p1_on)
        Lời giải tối ưu (p0_on=1, p1_on=1) chắc chắn khả đạt.
        Đây là kịch bản Trivial (lần lặp đầu tiên) trên mạng lớn.
        """
        objective_c = {'p0_on': 10, 'p1_on': 5, 'p2_on': 1, 'p3_on': 1}
        # Tên place trong file này là 'p0_on', 'p1_on', v.v.
        expected_marking = {'p0_on': 1, 'p1_on': 1, 'p2_on': 1, 'p3_on': 1}
        
        self._run_test("concurrent_toggles.pnml", 
                       objective_c, 
                       expect_found=True, 
                       expected_value=17.0, # 10 + 5 + 1 + 1
                       expected_marking=expected_marking)

# --- Chạy test ---
if __name__ == '__main__':
    unittest.main()