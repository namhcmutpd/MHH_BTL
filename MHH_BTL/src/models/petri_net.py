from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple


@dataclass
class PetriNet:
    """Data structure representing a 1-safe Petri net"""
    places: Dict[str, int] = field(default_factory=dict)           # place_id -> initial_marking
    transitions: Set[str] = field(default_factory=set)             # transition IDs
    input_arcs: Dict[str, List[str]] = field(default_factory=dict) # transition_id -> [input_place_ids]
    output_arcs: Dict[str, List[str]] = field(default_factory=dict) # transition_id -> [output_place_ids]
    
    def __post_init__(self):
        """Initialize empty lists for arcs if not provided"""
        for transition in self.transitions:
            if transition not in self.input_arcs:
                self.input_arcs[transition] = []
            if transition not in self.output_arcs:
                self.output_arcs[transition] = []
    
    def get_initial_marking_vector(self, place_order: List[str]) -> Tuple[int]:
        """Convert initial marking to vector representation based on place order"""
        return tuple(self.places.get(place_id, 0) for place_id in place_order)
    
    def get_place_order(self) -> List[str]:
        """Get consistent ordering of places for vector representation"""
        places = list(self.places.keys())
        
        def natural_sort_key(s):
            import re
            parts = re.split(r'(\d+)', s)
            return [int(part) if part.isdigit() else part for part in parts]

        return sorted(places, key=natural_sort_key)
    
    def __str__(self) -> str:
        """String representation for debugging"""
        return (f"PetriNet(places={len(self.places)}, "
                f"transitions={len(self.transitions)}, "
                f"input_arcs={sum(len(arcs) for arcs in self.input_arcs.values())}, "
                f"output_arcs={sum(len(arcs) for arcs in self.output_arcs.values())})")