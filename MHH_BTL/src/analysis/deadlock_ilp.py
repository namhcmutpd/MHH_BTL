import time
from dd import autoref as _bdd
from dataclasses import dataclass
from typing import Dict, Optional, Tuple, List 
from pulp import (
    LpProblem, LpVariable, LpMinimize, LpBinary, 
    lpSum, LpStatus, PULP_CBC_CMD
)

from src.models.petri_net import PetriNet
from src.analysis.Reachability_sym import SymbolicResult
from src.analysis.BDD_symbolic import BDDEncoding

# ===============================
# Result Data Class 
# ===============================
"""Stores the result of the deadlock search."""
@dataclass
class DeadlockResult:
    found: bool
    deadlock_marking: Optional[Dict[str, int]]
    execution_time: float
    checked_candidates_count: int 
    candidates_checked_list: List[Dict[str, int]] 

# ===============================
# ILP Model Builder
# ===============================
"""
    Builds the ILP model to find a 'dead marking'. A marking M is 'dead' if all transitions t are not enabled.
    Condition for t to be NOT enabled: At least one of its input places 'p' must have 0 tokens (m_p = 0).
"""
def _build_dead_marking_ilp(net: PetriNet) -> Tuple[LpProblem, Dict[str, LpVariable]]:
    prob = LpProblem("FindDeadMarking", LpMinimize)
    
    # 1. Create variables by adding binary variables (m_p_name) for each place. If place p has tokens, m_p_name = 1; else m_p_name = 0.
    place_order = net.get_place_order()
    m = {
        p_name: LpVariable(f"m_{p_name}", cat=LpBinary)
        for p_name in place_order
    }
    
    # 2. Create constraints for all transitions.
    for t_id in net.transitions:
        input_places = net.input_arcs.get(t_id, [])
        
        # Handle transitions with no input places -> always enabled
        if not input_places:
            # Create an impossible constraint to ensure no dead marking can satisfy this transition.
            prob += (1 >= 2, f"Constraint_impossible_transition_{t_id}")
            continue
            
        # Constraint: At least 1 input place must be 0.
        constraint = lpSum(1 - m[p_name] for p_name in input_places) >= 1
        prob += (constraint, f"Constraint_dead_{t_id}")
        
    # 3. Objective: Just find a feasible solution.
    prob += 0 # Dummy objective
    return prob, m

# ===============================
# BDD Marking Checker
# ===============================
"""
    Checks if a marking (from ILP) exists in the BDD 'S' (reachable set).
"""
def _check_marking_in_bdd(
    marking_dict: Dict[str, int], 
    s_bdd: _bdd.Function, 
    enc: BDDEncoding
) -> bool:
    
    bdd = enc.bdd
    minterm = bdd.true
    
    # Build the BDD for specific marking
    for p_name in enc.place_order:
        val = marking_dict.get(p_name, 0)
        # Lấy đúng tên biến đã được sanitize từ enc.x_vars
        var_name = enc.x_vars[enc.place_order.index(p_name)]
        var = bdd.var(var_name)
        minterm &= var if val else ~var
        
    # Check if minterm intersects with S
    return (s_bdd & minterm) != bdd.false

# ===============================
# Main Deadlock Finder 
# ===============================
"""
    1. Use ILP to find 'dead marking' candidates.
    2. Use BDD 'S' (reachable set) to check if the candidate is 'reachable'.
"""
def find_deadlock_ilp_bdd(
    net: PetriNet, 
    symbolic_result: SymbolicResult
) -> DeadlockResult:
    
    start_time = time.time()
    
    prob, m_vars = _build_dead_marking_ilp(net)
    s_bdd = symbolic_result.S
    encoding = symbolic_result.enc
    if encoding is None:
        raise ValueError("SymbolicResult.enc is None. Did you forget to run Task 3 with cleanup=False?")

    
    checked_candidates_count = 0 
    candidates_checked_list = [] 
    solver_instance = PULP_CBC_CMD(msg=0)
    
    while True:
        # 1. Ask the ILP solver for one dead marking
        prob.solve(solver_instance) 
        checked_candidates_count += 1
        
        # 2. Check if the solver found a solution
        if LpStatus[prob.status] != 'Optimal':
            break # No more (dead marking) solutions left
            
        # 3. Extract the candidate marking from the ILP result
        candidate_marking = {}
        for p_name in m_vars:
            value = m_vars[p_name].varValue
            candidate_marking[p_name] = int(value) if value is not None else 0
        
        candidates_checked_list.append(candidate_marking)
        
        # 4. Check if this marking is 'reachable' (using BDD)
        if _check_marking_in_bdd(candidate_marking, s_bdd, encoding):
            # Found a reachable deadlock marking
            return DeadlockResult(
                found=True,
                deadlock_marking=candidate_marking,
                execution_time=time.time() - start_time,
                checked_candidates_count=checked_candidates_count,
                candidates_checked_list=candidates_checked_list
            )
            
        # 5. Not reachable. Add exclusion constraint
        exclude_constraint = lpSum(
            m_vars[p_name] if val == 0 else (1 - m_vars[p_name])
            for p_name, val in candidate_marking.items()
        ) >= 1
        
        prob += exclude_constraint

    # Cycled through all 'dead markings' and none were 'reachable'
    return DeadlockResult(
        found=False,
        deadlock_marking=None,
        execution_time=time.time() - start_time,
        checked_candidates_count=checked_candidates_count - 1, 
        candidates_checked_list=candidates_checked_list
    )