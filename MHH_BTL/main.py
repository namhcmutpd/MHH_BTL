import sys
import os
import argparse
from typing import Optional

# Add current directory to Python path
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))


from parser.pnml_parser import parse_pnml
from analysis.explicit_reachability import compute_reachable_markings, Algorithm
from utils.helpers import print_petri_net_info


def main():
    parser = argparse.ArgumentParser(description="Petri Net Reachability Analyzer")
    parser.add_argument("pnml_file", help="Path to PNML file")
    parser.add_argument("--algorithm", choices=["BFS", "DFS"], default="BFS", 
                       help="Search algorithm (default: BFS)")
    parser.add_argument("--verbose", "-v", action="store_true", 
                       help="Show detailed information")
    
    args = parser.parse_args()
    
    try:
        print(f"Parsing PNML file: {args.pnml_file}")
        petri_net = parse_pnml(args.pnml_file)
        print("Successfully parsed PNML file!")
        if args.verbose:
            print_petri_net_info(petri_net)
            print("\n" + "="*50 + "\n")
        
        print(f"Computing reachable markings using {args.algorithm}...")
        result = compute_reachable_markings(petri_net, args.algorithm)
        # Print results
        result.print_summary()
    except FileNotFoundError as e:
        print(f"Error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"Analysis failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()  