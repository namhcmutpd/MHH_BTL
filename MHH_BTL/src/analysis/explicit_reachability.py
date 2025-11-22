import time
import collections
from typing import Set, List, Dict, Tuple, Optional
from enum import Enum
from dataclasses import dataclass, field
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from src.models.petri_net import PetriNet
from src.analysis.marking import Marking, MarkingFactory

class Algorithm(Enum):
    """Supported search algorithms"""
    BFS = "breadth_first_search"
    DFS = "depth_first_search"


@dataclass
class ReachabilityResult:
    """Container for reachability analysis results"""
    reachable_markings: Set[Marking]
    marking_count: int
    execution_time: float
    algorithm_used: Algorithm
    initial_marking: Marking
    explored_count: int = field(default=0)
    
    def __post_init__(self):
        """Calculate derived metrics"""
        self.marking_count = len(self.reachable_markings)
    
    def get_marking_list(self) -> List[Marking]:
        """Get sorted list of reachable markings"""
        return sorted(self.reachable_markings, key=lambda m: m.vector)
    
    def print_summary(self) -> None:
        """Print analysis summary"""
        print("=== REACHABILITY ANALYSIS RESULTS ===")
        print(f"Algorithm: {self.algorithm_used.value}")
        print(f"Total reachable markings: {self.marking_count}")
        print(f"Markings explored: {self.explored_count}")
        print(f"Execution time: {self.execution_time:.6f} seconds")
        print(f"Initial marking: {self.initial_marking}")
        
        # Print first few markings if not too many
        if self.marking_count <= 10:
            print("\nReachable markings:")
            for i, marking in enumerate(self.get_marking_list()):
                print(f"  M{i}: {marking}")
        else:
            print(f"\nFirst 5 reachable markings:")
            markings = self.get_marking_list()
            for i in range(min(5, len(markings))):
                print(f"  M{i}: {markings[i]}")
            print(f"  ... and {self.marking_count - 5} more")


class ExplicitReachabilityAnalyzer:
    """
    Computes all reachable markings using explicit state space exploration
    with BFS or DFS algorithm
    """
    
    def __init__(self, petri_net: PetriNet):
        self.petri_net = petri_net
        self.place_order = petri_net.get_place_order()
        self.place_to_index = {place_id: idx for idx, place_id in enumerate(self.place_order)}
    
    def _is_transition_enabled(self, transition_id: str, marking: Marking) -> bool:
        """
        Check if a transition is enabled in the given marking
        
        Args:
            transition_id: ID of the transition to check
            marking: Current marking
            
        Returns:
            True if transition is enabled, False otherwise
        """
        if transition_id not in self.petri_net.input_arcs:
            return False
            
        input_places = self.petri_net.input_arcs[transition_id]
        
        # Check if all input places have at least 1 token
        for place_id in input_places:
            token_count = marking.get_token_count(place_id)
            if token_count < 1:
                return False
                
        return True
    
    def _get_enabled_transitions(self, marking: Marking) -> List[str]:
        """
        Get all enabled transitions in the given marking
        
        Args:
            marking: Current marking
            
        Returns:
            List of enabled transition IDs
        """
        enabled_transitions = []
        for transition_id in self.petri_net.transitions:
            if self._is_transition_enabled(transition_id, marking):
                enabled_transitions.append(transition_id)
        return enabled_transitions
    
    def _fire_transition(self, transition_id: str, marking: Marking) -> Marking:
        """
        Fire a transition and return the new marking
        
        Args:
            transition_id: ID of the transition to fire
            marking: Current marking
            
        Returns:
            New marking after firing the transition
            
        Raises:
            ValueError: If transition is not enabled
        """
        if not self._is_transition_enabled(transition_id, marking):
            raise ValueError(f"Transition {transition_id} is not enabled in marking {marking}")
        
        # Create new marking vector
        new_vector = list(marking.vector)
        
        # Remove tokens from input places
        if transition_id in self.petri_net.input_arcs:
            for place_id in self.petri_net.input_arcs[transition_id]:
                idx = self.place_to_index[place_id]
                new_vector[idx] -= 1
                # For 1-safe nets, this should never go below 0
                if new_vector[idx] < 0:
                    raise ValueError(f"Negative tokens in place {place_id} after firing {transition_id}")
        
        # Add tokens to output places
        if transition_id in self.petri_net.output_arcs:
            for place_id in self.petri_net.output_arcs[transition_id]:
                idx = self.place_to_index[place_id]
                new_vector[idx] += 1
                # For 1-safe nets, this should never exceed 1
                if new_vector[idx] > 1:
                    raise ValueError(f"More than 1 token in place {place_id} after firing {transition_id}")
        
        return MarkingFactory.create_from_vector(tuple(new_vector), self.place_order)
    
    def _bfs_exploration(self, initial_marking: Marking) -> ReachabilityResult:
        """
        Perform BFS state space exploration
        
        Args:
            initial_marking: Starting marking
            
        Returns:
            ReachabilityResult with BFS exploration results
        """
        visited = set()
        queue = collections.deque()
        
        visited.add(initial_marking)
        queue.append(initial_marking)
        explored_count = 0
        
        start_time = time.time()
        
        while queue:
            current_marking = queue.popleft()
            explored_count += 1
            
            # Get all enabled transitions
            enabled_transitions = self._get_enabled_transitions(current_marking)
            
            # Fire each enabled transition
            for transition_id in enabled_transitions:
                new_marking = self._fire_transition(transition_id, current_marking)
                
                # If we haven't visited this marking, add to queue
                if new_marking not in visited:
                    visited.add(new_marking)
                    queue.append(new_marking)
        
        execution_time = time.time() - start_time
        
        return ReachabilityResult(
            reachable_markings=visited,
            marking_count=len(visited),
            execution_time=execution_time,
            algorithm_used=Algorithm.BFS,
            initial_marking=initial_marking,
            explored_count=explored_count
        )
    
    def _dfs_exploration(self, initial_marking: Marking) -> ReachabilityResult:
        """
        Perform DFS state space exploration
        
        Args:
            initial_marking: Starting marking
            
        Returns:
            ReachabilityResult with DFS exploration results
        """
        visited = set()
        stack = []
        
        visited.add(initial_marking)
        stack.append(initial_marking)
        explored_count = 0
        
        start_time = time.time()
        
        while stack:
            current_marking = stack.pop()
            explored_count += 1
            
            # Get all enabled transitions
            enabled_transitions = self._get_enabled_transitions(current_marking)
            
            # Fire each enabled transition
            for transition_id in enabled_transitions:
                new_marking = self._fire_transition(transition_id, current_marking)
                
                # If we haven't visited this marking, add to stack
                if new_marking not in visited:
                    visited.add(new_marking)
                    stack.append(new_marking)
        
        execution_time = time.time() - start_time
        
        return ReachabilityResult(
            reachable_markings=visited,
            marking_count=len(visited),
            execution_time=execution_time,
            algorithm_used=Algorithm.DFS,
            initial_marking=initial_marking,
            explored_count=explored_count
        )
    
    def compute_reachable_markings(self, algorithm: Algorithm = Algorithm.BFS) -> ReachabilityResult:
        """
        Compute all reachable markings from the initial marking
        
        Args:
            algorithm: Search algorithm to use (BFS or DFS)
            
        Returns:
            ReachabilityResult with analysis results
        """
        initial_marking = MarkingFactory.create_initial_marking(self.petri_net)
        
        if algorithm == Algorithm.BFS:
            return self._bfs_exploration(initial_marking)
        elif algorithm == Algorithm.DFS:
            return self._dfs_exploration(initial_marking)
        else:
            raise ValueError(f"Unsupported algorithm: {algorithm}")


# Convenience function
def compute_reachable_markings(petri_net: PetriNet, algorithm: str = "BFS") -> ReachabilityResult:
    """
    Convenience function to compute reachable markings
    
    Args:
        petri_net: Parsed Petri net
        algorithm: "BFS" or "DFS"
        
    Returns:
        ReachabilityResult with analysis results
    """
    algorithm_enum = Algorithm.BFS if algorithm.upper() == "BFS" else Algorithm.DFS
    analyzer = ExplicitReachabilityAnalyzer(petri_net)
    return analyzer.compute_reachable_markings(algorithm_enum)