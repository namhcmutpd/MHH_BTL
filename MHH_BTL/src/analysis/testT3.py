import unittest
import sys
import os
import tracemalloc  # <-- THÊM VÀO: Thư viện đo bộ nhớ

# --- Thiết lập đường dẫn ---
# (Giữ nguyên)
script_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(script_dir, '..', '..'))
sys.path.insert(0, project_root)

# --- Imports ---
# (Giữ nguyên)
from src.models.petri_net import PetriNet
from src.parser.pnml_parser import parse_pnml
from src.analysis.explicit_reachability import compute_reachable_markings
from .Reachability_sym import run_symbolic_from_net, SymbolicResult
from .BDD_symbolic import build_encoding_from_net, BDDEncoding, _sanitize, _prime_name

# (Giữ nguyên)
PNML_DIR = project_root

class TestTask3Complete(unittest.TestCase):
    """
    (Giữ nguyên)
    Bộ test tích hợp (Integration Test) cho toàn bộ Task 3.
    ...
    """

    def _run_and_compare(self, pnml_filename: str, expected_count: int) -> None:
        """
        Hàm helper NÂNG CẤP:
        1. Chạy Task 2 (Explicit) + đo Time/Memory.
        2. Chạy Task 3 (Symbolic) + đo Time/Memory.
        3. In so sánh và kiểm tra (assert).
        """
        pnml_path = os.path.join(PNML_DIR, pnml_filename)
        if not os.path.exists(pnml_path):
            print(f"\n[SKIPPED] Không tìm thấy file: {pnml_filename}")
            return

        # THAY ĐỔI: Đổi tên tiêu đề
        print(f"\n--- So sánh Hiệu năng: {pnml_filename} ---")
        
        # --- 1. Chạy Task 2 (Explicit) ---
        net = parse_pnml(pnml_path) # Parse 1 lần bên ngoài
        
        tracemalloc.start() # Bắt đầu đo bộ nhớ
        explicit_res = compute_reachable_markings(net, "BFS")
        explicit_peak_mem = tracemalloc.get_traced_memory()[1] / 1024 # Lấy Peak Mem (KiB)
        tracemalloc.stop()
        
        explicit_count = explicit_res.marking_count
        explicit_time = explicit_res.execution_time # Lấy time từ object result
        
        # --- 2. Chạy Task 3 (Symbolic) ---
        tracemalloc.start() # Bắt đầu đo bộ nhớ
        symbolic_res = run_symbolic_from_net(net) # Tái sử dụng 'net' đã parse
        symbolic_peak_mem = tracemalloc.get_traced_memory()[1] / 1024 # Lấy Peak Mem (KiB)
        tracemalloc.stop()
        
        symbolic_count = int(symbolic_res.count)
        symbolic_time = symbolic_res.time_sec # Lấy time từ object result

        # --- 3. THAY ĐỔI: In So sánh ---
        # Bỏ các print cũ, thay bằng print so sánh hiệu năng
        print(f"  [Task 2 Explicit] States: {explicit_count:<6} | Time: {explicit_time:8.6f}s | Peak Mem: {explicit_peak_mem:8.2f} KiB")
        print(f"  [Task 3 Symbolic] States: {symbolic_count:<6} | Time: {symbolic_time:8.6f}s | Peak Mem: {symbolic_peak_mem:8.2f} KiB")
        
        # --- 4. Kiểm tra (Assert) ---
        # (Giữ nguyên)
        self.assertEqual(
            symbolic_count, 
            explicit_count,
            f"LỖI {pnml_filename}: Symbolic count ({symbolic_count}) "
            f"không khớp Explicit count ({explicit_count})"
        )
        self.assertEqual(
            symbolic_count,
            expected_count,
            f"LỖI {pnml_filename}: Count ({symbolic_count}) "
            f"không khớp số lượng mong đợi ({expected_count})"
        )
        # (Giữ nguyên)
        print(f"  [PASSED] Counts match: {symbolic_count}")

    # ===== CÁC TEST CASE =====
    
    # (Tất cả các hàm test_01, test_02... đều được giữ nguyên)
    def test_01_simple_net(self):
        """Test file 'test_net.pnml' (P1 -> P2 -> P3)"""
        self._run_and_compare("test_net.pnml", expected_count=3)

    def test_02_mutex_net(self):
        """Test file 'mutex.pnml' (Tương tranh tài nguyên)"""
        self._run_and_compare("mutex.pnml", expected_count=3)

    def test_03_concurrency_net(self):
        """Test file 'concurrency.pnml' (Fork-Join)"""
        # Đã sửa tên test của bạn từ 'test9.pnml' thành 'concurrency.pnml'
        # để khớp với mô tả (Fork-Join)
        self._run_and_compare("concurrency.pnml", expected_count=6)

    def test_04_deadlock_net(self):
        """Test file 'deadlock.pnml' (Chờ đợi vòng)"""
        self._run_and_compare("deadlock.pnml", expected_count=6)

    def test_05_edge_case_no_transitions(self):
        """Test 1: Mạng không có transition"""
        # THAY ĐỔI: Bỏ print, vì _run_and_compare đã làm
        net = PetriNet(places={'p1': 1, 'p2': 0}, transitions=set())
        
        tracemalloc.start()
        res = run_symbolic_from_net(net)
        mem = tracemalloc.get_traced_memory()[1] / 1024
        tracemalloc.stop()

        print(f"\n--- So sánh Hiệu năng: Edge Case (No transitions) ---")
        print(f"  [Task 3 Symbolic] States: {int(res.count):<6} | Time: {res.time_sec:8.6f}s | Peak Mem: {mem:8.2f} KiB")
        
        self.assertEqual(res.count, 1)
        self.assertEqual(res.iterations, 1) # Phải dừng ngay vòng 1
        print("  [PASSED] Counts match: 1")

    def test_06_edge_case_initial_deadlock(self):
        """Test 2: Mạng có trạng thái ban đầu là deadlock"""
        # THAY ĐỔI: Bỏ print, vì _run_and_compare đã làm
        net = PetriNet(
            places={'p1': 1, 'p2': 0},
            transitions={'t1'},
            input_arcs={'t1': ['p2']}, # t1 cần p2, nhưng p2 trống
            output_arcs={'t1': ['p1']}
        )
        
        tracemalloc.start()
        res = run_symbolic_from_net(net)
        mem = tracemalloc.get_traced_memory()[1] / 1024
        tracemalloc.stop()

        print(f"\n--- So sánh Hiệu năng: Edge Case (Initial dead) ---")
        print(f"  [Task 3 Symbolic] States: {int(res.count):<6} | Time: {res.time_sec:8.6f}s | Peak Mem: {mem:8.2f} KiB")
        
        self.assertEqual(res.count, 1)
        self.assertEqual(res.iterations, 1) # Phải dừng ngay vòng 1
        print("  [PASSED] Counts match: 1")
    #def test_07_performance_toggles(self):
        #"""Test file 'concurrent_toggles.pnml' (16 places, 2^8 = 256 states)"""
        #print("\n--- Testing: 'concurrent_toggles.pnml' (256 states) ---")
        #self._run_and_compare("concurrent_toggles.pnml", expected_count=256)
    #def test_08_performance_toggles_12(self):
        #"""Test file 'concurrent_toggles_net.pnml' (24 places, 2^12 = 4096 states)"""
        #print("\n--- Testing: 'concurrent_toggles_net.pnml' (4096 states) ---")
        #self._run_and_compare("concurrent_toggles_net.pnml", expected_count=4096)
# --- Chạy test ---
# (Giữ nguyên)
if __name__ == '__main__':
    unittest.main()