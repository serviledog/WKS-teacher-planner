import sys, unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'planner'))
from lesson_library import atp_topic  # noqa: E402

LIBRARY = {'subject_template': 'NST', 'grade': '6', 'modules': [
    {'id': 'NST6-T1-PHOTO', 'title': 'Photosynthesis', 'sections': [{'id': 'S1', 'title': 'Plants and food'}]},
    {'id': 'NST6-T1-NUTR', 'title': 'Nutrients in food', 'sections': [{'id': 'S2', 'title': 'Food groups'}]}]}
LESSON = {'module_id': 'NST6-T1-PHOTO', 'section_id': 'S1', 'title': 'What do green plants need?'}


def planner(*topics):
    return SimpleNamespace(data={'topics': {k: {'code': code, 'term': term, 'title': title}
                                            for k, code, term, title in topics}})


class AtpTopicForLibraryLesson(unittest.TestCase):
    def test_matches_by_name_within_the_term(self):
        p = planner(('a', 'NST6', 1, 'Nutrients in food'), ('b', 'NST6', 1, 'Life and Living: Photosynthesis in plants'),
                    ('c', 'NST6', 2, 'Photosynthesis'), ('d', 'MAT', 1, 'Photosynthesis'))
        self.assertEqual(atp_topic(p, 'NST6', 1, LIBRARY, LESSON), 'b')

    def test_linked_topic_wins_and_no_guess_without_a_match(self):
        p = planner(('LIB-NST6-T1-PHOTO', 'NST6', 1, 'Anything'), ('b', 'NST6', 1, 'Photosynthesis'))
        self.assertEqual(atp_topic(p, 'NST6', 1, LIBRARY, LESSON), 'LIB-NST6-T1-PHOTO')
        self.assertEqual(atp_topic(planner(('a', 'NST6', 1, 'Solids, liquids and gases')), 'NST6', 1, LIBRARY, LESSON), '')


if __name__ == '__main__':
    unittest.main()
