import unittest
import os
import tempfile

from src.parser.pnml_parser import PNMLParser, parse_pnml
from src.parser.validators import ValidationError, ParserError


class TestPNMLParser(unittest.TestCase):
    
    def setUp(self):
        self.parser = PNMLParser()
        self.test_data_dir = os.path.join(os.path.dirname(__file__), 'test_data')
    
    def test_parse_valid_net(self):
        """Test parsing a valid PNML file"""
        file_path = os.path.join(self.test_data_dir, 'simple_net.pnml')
        petri_net = self.parser.parse(file_path)
        
        # Check places
        self.assertEqual(len(petri_net.places), 3)
        self.assertEqual(petri_net.places['p0'], 1)
        self.assertEqual(petri_net.places['p1'], 0)
        self.assertEqual(petri_net.places['p2'], 0)
        
        # Check transitions
        self.assertEqual(len(petri_net.transitions), 2)
        self.assertIn('t0', petri_net.transitions)
        self.assertIn('t1', petri_net.transitions)
        
        # Check arcs
        self.assertEqual(petri_net.input_arcs['t0'], ['p0'])
        self.assertEqual(petri_net.output_arcs['t0'], ['p1'])
        self.assertEqual(petri_net.input_arcs['t1'], ['p1'])
        self.assertEqual(petri_net.output_arcs['t1'], ['p2'])
    
    def test_parse_invalid_file(self):
        """Test parsing a non-existent file"""
        with self.assertRaises(FileNotFoundError):
            self.parser.parse('non_existent_file.pnml')
    
    def test_parse_invalid_net(self):
        """Test parsing an invalid PNML file"""
        file_path = os.path.join(self.test_data_dir, 'invalid_net.pnml')
        with self.assertRaises(ValidationError):
            self.parser.parse(file_path)
    
    def test_convenience_function(self):
        """Test the convenience parse function"""
        file_path = os.path.join(self.test_data_dir, 'simple_net.pnml')
        petri_net = parse_pnml(file_path)
        self.assertIsNotNone(petri_net)
        self.assertEqual(len(petri_net.places), 3)
    
    def test_missing_initial_marking(self):
        """Test parsing place without initial marking"""
        pnml_content = '''<?xml version="1.0" encoding="UTF-8"?>
<pnml xmlns="http://www.pnml.org/version-2009/grammar/pnml">
    <net id="net1">
        <place id="p0"/>  <!-- No initial marking -->
        <transition id="t0"/>
    </net>
</pnml>'''
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.pnml', delete=False) as f:
            f.write(pnml_content)
            temp_file = f.name
        
        try:
            petri_net = self.parser.parse(temp_file)
            self.assertEqual(petri_net.places['p0'], 0)  # Should default to 0
        finally:
            os.unlink(temp_file)


if __name__ == '__main__':
    unittest.main()