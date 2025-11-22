import unittest
import os
import tempfile
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.parser.pnml_parser import parse_pnml
from src.analysis.explicit_reachability import ExplicitReachabilityAnalyzer, Algorithm
from src.analysis.marking import MarkingFactory


class TestReachabilityAnalysis(unittest.TestCase):
    
    def setUp(self):
        self.test_data_dir = os.path.join(os.path.dirname(__file__), 'test_data')
    
    def create_simple_net_pnml(self) -> str:
        """Create a simple sequential net for testing"""
        pnml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<pnml xmlns="http://www.pnml.org/version-2009/grammar/pnml">
    <net id="simple_sequential">
        <place id="p0">
            <initialMarking><text>1</text></initialMarking>
        </place>
        <place id="p1">
            <initialMarking><text>0</text></initialMarking>
        </place>
        <place id="p2">
            <initialMarking><text>0</text></initialMarking>
        </place>
        <transition id="t0"/>
        <transition id="t1"/>
        <arc id="a0" source="p0" target="t0"/>
        <arc id="a1" source="t0" target="p1"/>
        <arc id="a2" source="p1" target="t1"/>
        <arc id="a3" source="t1" target="p2"/>
    </net>
</pnml>'''
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.pnml', delete=False) as f:
            f.write(pnml_content)
            return f.name
    
    def create_parallel_net_pnml(self) -> str:
        """Create a net with parallel transitions for testing"""
        pnml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<pnml xmlns="http://www.pnml.org/version-2009/grammar/pnml">
    <net id="parallel_net">
        <place id="p0">
            <initialMarking><text>1</text></initialMarking>
        </place>
        <place id="p1">
            <initialMarking><text>0</text></initialMarking>
        </place>
        <place id="p2">
            <initialMarking><text>0</text></initialMarking>
        </place>
        <transition id="t0"/>
        <transition id="t1"/>
        <arc id="a0" source="p0" target="t0"/>
        <arc id="a1" source="p0" target="t1"/>
        <arc id="a2" source="t0" target="p1"/>
        <arc id="a3" source="t1" target="p2"/>
    </net>
</pnml>'''
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.pnml', delete=False) as f:
            f.write(pnml_content)
            return f.name
    
    def test_sequential_net_bfs(self):
        """Test BFS on sequential net"""
        temp_file = self.create_simple_net_pnml()
        try:
            petri_net = parse_pnml(temp_file)
            analyzer = ExplicitReachabilityAnalyzer(petri_net)
            result = analyzer.compute_reachable_markings(Algorithm.BFS)
            
            # Sequential net should have 3 reachable markings
            self.assertEqual(result.marking_count, 3)
            self.assertEqual(result.algorithm_used, Algorithm.BFS)
            self.assertGreater(result.execution_time, 0)
            
        finally:
            os.unlink(temp_file)
    
    def test_sequential_net_dfs(self):
        """Test DFS on sequential net"""
        temp_file = self.create_simple_net_pnml()
        try:
            petri_net = parse_pnml(temp_file)
            analyzer = ExplicitReachabilityAnalyzer(petri_net)
            result = analyzer.compute_reachable_markings(Algorithm.DFS)
            
            # Should get same number of markings with DFS
            self.assertEqual(result.marking_count, 3)
            self.assertEqual(result.algorithm_used, Algorithm.DFS)
            
        finally:
            os.unlink(temp_file)
    
    def test_parallel_net(self):
        """Test net with parallel transitions"""
        temp_file = self.create_parallel_net_pnml()
        try:
            petri_net = parse_pnml(temp_file)
            analyzer = ExplicitReachabilityAnalyzer(petri_net)
            result = analyzer.compute_reachable_markings(Algorithm.BFS)
            
            # Parallel net: initial (1,0,0), then either (0,1,0) or (0,0,1)
            self.assertEqual(result.marking_count, 3)
            
        finally:
            os.unlink(temp_file)
    
    def test_initial_marking(self):
        """Test initial marking creation"""
        temp_file = self.create_simple_net_pnml()
        try:
            petri_net = parse_pnml(temp_file)
            initial_marking = MarkingFactory.create_initial_marking(petri_net)
            
            # Check initial marking values
            self.assertEqual(initial_marking.get_token_count("p0"), 1)
            self.assertEqual(initial_marking.get_token_count("p1"), 0)
            self.assertEqual(initial_marking.get_token_count("p2"), 0)
            self.assertEqual(initial_marking.vector, (1, 0, 0))
            
        finally:
            os.unlink(temp_file)
    
    def test_transition_enabled(self):
        """Test transition enabling logic"""
        temp_file = self.create_simple_net_pnml()
        try:
            petri_net = parse_pnml(temp_file)
            analyzer = ExplicitReachabilityAnalyzer(petri_net)
            initial_marking = MarkingFactory.create_initial_marking(petri_net)
            
            # t0 should be enabled in initial marking
            self.assertTrue(analyzer._is_transition_enabled("t0", initial_marking))
            # t1 should not be enabled in initial marking
            self.assertFalse(analyzer._is_transition_enabled("t1", initial_marking))
            
        finally:
            os.unlink(temp_file)
    
    def test_transition_firing(self):
        """Test transition firing logic"""
        temp_file = self.create_simple_net_pnml()
        try:
            petri_net = parse_pnml(temp_file)
            analyzer = ExplicitReachabilityAnalyzer(petri_net)
            initial_marking = MarkingFactory.create_initial_marking(petri_net)
            
            # Fire t0 from initial marking
            new_marking = analyzer._fire_transition("t0", initial_marking)
            
            # Check new marking
            self.assertEqual(new_marking.get_token_count("p0"), 0)
            self.assertEqual(new_marking.get_token_count("p1"), 1)
            self.assertEqual(new_marking.get_token_count("p2"), 0)
            
        finally:
            os.unlink(temp_file)


if __name__ == '__main__':
    unittest.main()