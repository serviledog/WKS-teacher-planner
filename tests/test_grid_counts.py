import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'planner'))
import grids  # noqa: E402


def subject(code, group='7A', grid='Class', **extra):
    return {'code': code, 'short_code': code.split('-')[-1], 'group': group, 'grid': grid, 'teaches': True, **extra}


SUBJECTS = {
    '7A-ENG': subject('7A-ENG'), '7A-MAT': subject('7A-MAT'), '7A-LO': subject('7A-LO'),
    '7A-PE': subject('7A-PE', counts_towards='LO'),
    'LIB': subject('LIB', group='School', grid='Other', addon=True, counts_towards='ENG'),
    'ASM': subject('ASM', group='School', grid='Other', addon=True, counts_towards='KEEP'),
    'MUS': subject('MUS', group='School', grid='Other', addon=True, counts_towards=''),
}


class GridCounts(unittest.TestCase):
    def counted(self, lessons, overlays=()):
        g = {'classes': {'7A': grids.empty()}, 'overlays': {'7A': grids.empty()}, 'own': grids.empty(), 'class_group': '7A'}
        for slot, code in lessons:
            g['classes']['7A']['A'][0][slot] = code
        for slot, code in overlays:
            g['overlays']['7A']['A'][0][slot] = code
        return {code: len(v['A']) for code, v in grids.counts(g, SUBJECTS).items() if v['A']}

    def test_assembly_leaves_the_lesson_its_time(self):
        self.assertEqual(self.counted([(0, '7A-MAT'), (1, '7A-MAT')], [(0, 'ASM')]), {'7A-MAT': 2, 'ASM': 1})

    def test_library_counts_towards_english_and_music_takes_the_lesson_time(self):
        self.assertEqual(self.counted([(0, '7A-MAT'), (1, '7A-MAT')], [(0, 'LIB')]), {'7A-MAT': 1, 'LIB': 1, '7A-ENG': 1})
        self.assertEqual(self.counted([(0, '7A-MAT'), (1, '7A-MAT')], [(0, 'MUS')]), {'7A-MAT': 1, 'MUS': 1})

    def test_pe_counts_towards_life_orientation(self):
        self.assertEqual(self.counted([(0, '7A-PE'), (1, '7A-PE'), (2, '7A-LO')]), {'7A-PE': 2, '7A-LO': 3})


if __name__ == '__main__':
    unittest.main()
