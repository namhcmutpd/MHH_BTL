import time
from dd import autoref as _bdd
from dataclasses import dataclass
from typing import Dict, Optional, Tuple, List
from pulp import (
    LpProblem, LpVariable, LpMaximize, LpBinary,
    lpSum, LpStatus, PULP_CBC_CMD
)

from src.models.petri_net import PetriNet
from src.analysis.Reachability_sym import SymbolicResult
from src.analysis.BDD_symbolic import BDDEncoding

# ===============================
# Result Data Class
# ===============================
@dataclass
class OptimizationResult:
    """Lưu trữ kết quả của phép tìm kiếm tối ưu"""
    found: bool
    optimal_marking: Optional[Dict[str, int]]
    optimal_value: Optional[float]
    execution_time: float
    checked_candidates_count: int

# ===============================
# BDD Marking Checker
# ===============================
def _check_marking_in_bdd(
    marking_dict: Dict[str, int],
    s_bdd: _bdd.Function,
    enc: BDDEncoding
) -> bool:
    """Kiểm tra xem marking (từ ILP) có tồn tại trong BDD 'S' (tập khả đạt)"""
    bdd = enc.bdd
    minterm = bdd.true

    # Xây dựng BDD cho marking cụ thể
    for p_name in enc.place_order:
        val = marking_dict.get(p_name, 0)
        # Lấy đúng tên biến đã được sanitize từ enc.x_vars
        var_name = enc.x_vars[enc.place_order.index(p_name)]
        var = bdd.var(var_name)
        minterm &= var if val else ~var

    # Kiểm tra xem minterm có giao với S không
    return (s_bdd & minterm) != bdd.false

# ===============================
# Main Optimization Finder
# ===============================
def find_optimal_marking(
    net: PetriNet,
    symbolic_result: SymbolicResult,
    objective_c: Dict[str, int] # Vector trọng số c
) -> OptimizationResult:
    """
    1. Dùng ILP để TỐI ĐA HÓA c^T * M.
    2. Dùng BDD 'S' (tập khả đạt) để kiểm tra xem marking tối ưu có khả đạt không.
    3. Nếu không, thêm ràng buộc loại trừ và lặp lại.
    """
    start_time = time.time()

    # --- 1. Thiết lập bài toán ILP ---
    prob = LpProblem("OptimizeMarking", LpMaximize) 
    place_order = net.get_place_order()

    # Tạo các biến nhị phân m_p cho mỗi place
    m_vars = {
        p_name: LpVariable(f"m_{p_name}", cat=LpBinary)
        for p_name in place_order
    }

    # --- 2. Thêm hàm mục tiêu ---
    objective_terms = []
    for p_name in place_order:
        # Lấy trọng số c, mặc định là 0 nếu không được cung cấp
        weight = objective_c.get(p_name, 0)
        if weight != 0:
            objective_terms.append(weight * m_vars[p_name])
    
    prob += lpSum(objective_terms) # Đặt hàm mục tiêu là "Maximize"

    # --- 3. Thiết lập BDD Checker ---
    s_bdd = symbolic_result.S
    encoding = symbolic_result.enc
    if encoding is None:
        raise ValueError("SymbolicResult.enc is None. Đã quên chạy Task 3 với cleanup=False?")

    checked_candidates_count = 0
    solver_instance = PULP_CBC_CMD(msg=0) # Tắt log của solver

    while True:
        # 1. Yêu cầu solver tìm 1 marking tối ưu
        prob.solve(solver_instance)
        checked_candidates_count += 1

        # 2. Kiểm tra xem solver có tìm được lời giải không
        if LpStatus[prob.status] != 'Optimal':
            # Hết không gian để tìm (đã loại trừ tất cả)
            # Điều này có nghĩa là tập S rỗng, hoặc có lỗi.
            break # Không tìm thấy lời giải

        # 3. Trích xuất ứng cử viên tối ưu (candidate)
        candidate_marking = {}
        for p_name in m_vars:
            value = m_vars[p_name].varValue
            candidate_marking[p_name] = int(value) if value is not None else 0

        # 4. KIỂM TRA: Ứng cử viên này có khả đạt (nằm trong S) không?
        if _check_marking_in_bdd(candidate_marking, s_bdd, encoding):
            # Đã tìm thấy.
            # Ứng cử viên này là tối ưu trong một không gian lớn và nó cũng nằm trong không gian S.
            # => Đây chính là lời giải tối ưu.
            
            optimal_value = prob.objective.value()
            
            return OptimizationResult(
                found=True,
                optimal_marking=candidate_marking,
                optimal_value=optimal_value,
                execution_time=time.time() - start_time,
                checked_candidates_count=checked_candidates_count
            )

        # 5. KHÔNG KHẢ ĐẠT. Thêm ràng buộc loại trừ
        exclude_constraint = lpSum(
            m_vars[p_name] if val == 0 else (1 - m_vars[p_name])
            for p_name, val in candidate_marking.items()
        ) >= 1

        prob += exclude_constraint # Thêm "vết cắt" và lặp lại

    # Đã lặp qua tất cả nhưng không tìm thấy (ví dụ: S rỗng)
    return OptimizationResult(
        found=False,
        optimal_marking=None,
        optimal_value=None,
        execution_time=time.time() - start_time,
        checked_candidates_count=checked_candidates_count - 1
    )