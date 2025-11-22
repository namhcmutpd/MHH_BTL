from typing import Set, Dict, List
from src.models.petri_net import PetriNet


class ParserError(Exception):
    """Base exception for PNML parsing errors"""
    pass


class ValidationError(ParserError):
    """Raised when PNML validation fails"""
    pass


class PNMLValidator:
    """Validates PNML file consistency and structure"""
    
    @staticmethod
    def validate_places_transitions(petri_net: PetriNet) -> None:
        """Validate that places and transitions have unique IDs"""
        place_ids = set(petri_net.places.keys())
        transition_ids = petri_net.transitions
        
        # Check for duplicate IDs between places and transitions
        duplicates = place_ids.intersection(transition_ids)
        if duplicates:
            raise ValidationError(
                f"Duplicate IDs found between places and transitions: {duplicates}"
            )
    
    @staticmethod
    def validate_arcs_references(petri_net: PetriNet) -> None:
        """Validate that all arc references point to existing nodes"""
        all_nodes = set(petri_net.places.keys()).union(petri_net.transitions)
        
        # Check input arcs
        for transition_id, input_places in petri_net.input_arcs.items():
            if transition_id not in petri_net.transitions:
                raise ValidationError(
                    f"Input arc references non-existent transition: {transition_id}"
                )
            for place_id in input_places:
                if place_id not in petri_net.places:
                    raise ValidationError(
                        f"Input arc references non-existent place: {place_id}"
                    )
        
        # Check output arcs
        for transition_id, output_places in petri_net.output_arcs.items():
            if transition_id not in petri_net.transitions:
                raise ValidationError(
                    f"Output arc references non-existent transition: {transition_id}"
                )
            for place_id in output_places:
                if place_id not in petri_net.places:
                    raise ValidationError(
                        f"Output arc references non-existent place: {place_id}"
                    )
    
    @staticmethod
    def validate_bipartite_property(petri_net: PetriNet) -> None:
        """Validate that arcs only connect places to transitions or transitions to places"""
        # This is implicitly validated by how we parse arcs in PNMLParser
        # Input arcs: place -> transition, Output arcs: transition -> place
        # The structure itself enforces bipartite property
        pass
    
    @staticmethod
    def validate_complete(petri_net: PetriNet) -> None:
        """Run all validations"""
        PNMLValidator.validate_places_transitions(petri_net)
        PNMLValidator.validate_arcs_references(petri_net)
        PNMLValidator.validate_bipartite_property(petri_net)