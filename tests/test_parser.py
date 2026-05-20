import unittest
from pathlib import Path
from backend.musicxml_parser import MusicXMLParser
from music21 import stream, note

class TestParser(unittest.TestCase):
    def setUp(self):
        self.s = stream.Score()
        p = stream.Part()
        m = stream.Measure()
        m.append(note.Note('C4', type='quarter'))
        p.append(m)
        self.s.append(p)
        
        self.temp_file = "test_score.xml"
        self.s.write('musicxml', fp=self.temp_file)

    def test_load_and_extract(self):
        parser = MusicXMLParser(self.temp_file)
        self.assertTrue(parser.load())
        elements = parser.extract_elements()
        
        self.assertGreater(len(elements), 0)
        self.assertEqual(elements[0]['tipus'], 'Note')

    def tearDown(self):
        Path(self.temp_file).unlink(missing_ok=True)

if __name__ == '__main__':
    unittest.main()
