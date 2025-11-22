from typing import Tuple, List, Dict, Set
import collections
from dataclasses import dataclass, field
from src.models.petri_net import PetriNet


@dataclass
class Marking:
    """Represents a marking state in the Petri net"""
    vector: Tuple[int, ...]
    place_order: List[str]
    
    def __post_init__(self):
        """Validate that marking vector matches place order"""
        if len(self.vector) != len(self.place_order):
            raise ValueError("Marking vector length must match place order length")
    
    def __hash__(self):
        """Make marking hashable for set operations"""
        return hash(self.vector)
    
    def __eq__(self, other):
        """Compare markings based on their vector"""
        if not isinstance(other, Marking):
            return False
        return self.vector == other.vector
    
    def __str__(self):
        """String representation of marking"""
        place_markings = [f"{place}={token}" for place, token in zip(self.place_order, self.vector)]
        return "(" + ", ".join(place_markings) + ")"
    
    def get_token_count(self, place_id: str) -> int:
        """Get token count for a specific place"""
        if place_id not in self.place_order:
            raise ValueError(f"Place {place_id} not found in place order")
        index = self.place_order.index(place_id)
        return self.vector[index]
    
    def to_dict(self) -> Dict[str, int]:
        """Convert marking to dictionary representation"""
        return {place_id: token for place_id, token in zip(self.place_order, self.vector)}


class MarkingFactory:
    """Factory for creating and managing markings"""
    
    @staticmethod
    def create_initial_marking(petri_net: PetriNet) -> Marking:
        """Create initial marking from Petri net"""
        place_order = petri_net.get_place_order()
        marking_vector = petri_net.get_initial_marking_vector(place_order)
        return Marking(marking_vector, place_order)
    
    @staticmethod
    def create_from_vector(vector: Tuple[int, ...], place_order: List[str]) -> Marking:
        """Create marking from vector and place order"""
        return Marking(vector, place_order)