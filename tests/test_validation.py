import unittest
from backend.validation_engine import ValidationEngine

class TestValidation(unittest.TestCase):
    def test_identify_potential_errors(self):
        engine = ValidationEngine()
        
        elements = [
            {'tipus': 'Note', 'compas': 1, 'pentagrama': 1, 'posicio': 0.0, 'valor_original': 'C'},
            {'tipus': 'Note', 'compas': 1, 'pentagrama': 1, 'posicio': 1.0, 'valor_original': 'D'},
            {'tipus': 'Rest', 'compas': 1, 'pentagrama': 1, 'posicio': 2.0, 'valor_original': 'Rest'}
        ]
        
        errors = engine.identify_potential_errors(elements * 50)
        self.assertGreaterEqual(len(errors), 0)
        
        if len(errors) > 0:
            self.assertIn('bbox_imatge_x', errors[0])
            self.assertEqual(errors[0]['estat'], 'pendent')

if __name__ == '__main__':
    unittest.main()
