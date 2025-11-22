def print_petri_net_info(petri_net) -> None:
    """Print detailed information about the parsed Petri net"""
    print("=== PETRI NET INFORMATION ===")
    print(f"Places ({len(petri_net.places)}):")
    for place_id, marking in petri_net.places.items():
        print(f"  {place_id}: initial_marking={marking}")
    
    print(f"\nTransitions ({len(petri_net.transitions)}):")
    for transition_id in sorted(petri_net.transitions):
        print(f"  {transition_id}")
    
    print(f"\nInput Arcs:")
    for transition_id, places in petri_net.input_arcs.items():
        if places:  # Only print if there are input arcs
            print(f"  {transition_id} <- {', '.join(places)}")
    
    print(f"\nOutput Arcs:")
    for transition_id, places in petri_net.output_arcs.items():
        if places:  # Only print if there are output arcs
            print(f"  {transition_id} -> {', '.join(places)}")
    
    print(f"\nInitial Marking Vector: {petri_net.get_initial_marking_vector(petri_net.get_place_order())}")