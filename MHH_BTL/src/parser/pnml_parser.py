import xml.etree.ElementTree as ET
from typing import Optional
import os

from src.parser.validators import PNMLValidator, ParserError, ValidationError
from src.models.petri_net import PetriNet


class PNMLParser:
    """Parser for PNML (Petri Net Markup Language) files"""
    
    def __init__(self):
        self.namespace = '{http://www.pnml.org/version-2009/grammar/pnml}'
    
    def _remove_namespace(self, tag: str) -> str:
        """Remove namespace from XML tag"""
        if tag.startswith(self.namespace):
            return tag[len(self.namespace):]
        return tag
    
    def _parse_initial_marking(self, place_element: ET.Element) -> int:
        """Extract initial marking from place element"""
        # Look for initialMarking element
        for child in place_element:
            if self._remove_namespace(child.tag) == 'initialMarking':
                text_element = child.find(f'{self.namespace}text')
                if text_element is not None and text_element.text:
                    try:
                        return int(text_element.text)
                    except ValueError:
                        raise ParserError(
                            f"Invalid initial marking value: {text_element.text}"
                        )
        
        # Default to 0 if no initial marking found
        return 0
    
    def _parse_place(self, place_element: ET.Element) -> tuple[str, int]:
        """Parse a place element and return (place_id, initial_marking)"""
        place_id = place_element.get('id')
        if not place_id:
            raise ParserError("Place element missing 'id' attribute")
        
        initial_marking = self._parse_initial_marking(place_element)
        return place_id, initial_marking
    
    def _parse_transition(self, transition_element: ET.Element) -> str:
        """Parse a transition element and return transition_id"""
        transition_id = transition_element.get('id')
        if not transition_id:
            raise ParserError("Transition element missing 'id' attribute")
        
        return transition_id
    
    def _parse_arc(self, arc_element: ET.Element, petri_net: PetriNet) -> None:
        """Parse an arc element and update the Petri net structure"""
        arc_id = arc_element.get('id')
        source_id = arc_element.get('source')
        target_id = arc_element.get('target')
        
        if not all([arc_id, source_id, target_id]):
            raise ParserError(f"Arc element missing required attributes: id={arc_id}, source={source_id}, target={target_id}")
        
        # Determine arc type and update appropriate structure
        if source_id in petri_net.places and target_id in petri_net.transitions:
            # Input arc: place -> transition
            if target_id not in petri_net.input_arcs:
                petri_net.input_arcs[target_id] = []
            petri_net.input_arcs[target_id].append(source_id)
            
        elif source_id in petri_net.transitions and target_id in petri_net.places:
            # Output arc: transition -> place
            if source_id not in petri_net.output_arcs:
                petri_net.output_arcs[source_id] = []
            petri_net.output_arcs[source_id].append(target_id)
            
        else:
            raise ValidationError(
                f"Arc {arc_id} violates bipartite property or references non-existent nodes: "
                f"source={source_id}, target={target_id}"
            )
    
    def parse(self, file_path: str) -> PetriNet:
        """
        Parse a PNML file and return a PetriNet object
        
        Args:
            file_path: Path to the PNML file
            
        Returns:
            PetriNet object with parsed data
            
        Raises:
            FileNotFoundError: If file doesn't exist
            ParserError: If PNML structure is invalid
            ValidationError: If consistency checks fail
        """
        # Check if file exists
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"PNML file not found: {file_path}")
        
        try:
            # Parse XML
            tree = ET.parse(file_path)
            root = tree.getroot()
            
            # Initialize Petri net
            petri_net = PetriNet()
            
            # Detect namespace dynamically (if any)
            tag = root.tag
            if tag.startswith("{"):
                ns_uri = tag.split("}")[0].strip("{")
                self.namespace = f"{{{ns_uri}}}"
            else:
                self.namespace = ""

            # Try to find <net> element (with or without namespace)
            net_element = root.find(f'{self.namespace}net')
            if net_element is None:
                # Try without namespace as fallback
                net_element = root.find('net')

            if net_element is None:
                raise ParserError("No 'net' element found in PNML file")

            arc_elements = []
            # Parse places, transitions, and arcs
            for element in net_element.iter():
                tag = self._remove_namespace(element.tag)
                
                if tag == 'place':
                    place_id, initial_marking = self._parse_place(element)
                    petri_net.places[place_id] = initial_marking
                    
                elif tag == 'transition':
                    transition_id = self._parse_transition(element)
                    petri_net.transitions.add(transition_id)
                    
                elif tag == 'arc':
                    arc_elements.append(element)
            
            for arc_element in arc_elements:
                self._parse_arc(arc_element, petri_net)
            # Run validations
            PNMLValidator.validate_complete(petri_net)
            
            return petri_net
            
        except ET.ParseError as e:
            raise ParserError(f"Invalid XML structure: {e}")
        except Exception as e:
            if isinstance(e, (ParserError, ValidationError)):
                raise
            raise ParserError(f"Unexpected error during parsing: {e}")


# Convenience function
def parse_pnml(file_path: str) -> PetriNet:
    """Convenience function to parse PNML file"""
    parser = PNMLParser()
    return parser.parse(file_path)