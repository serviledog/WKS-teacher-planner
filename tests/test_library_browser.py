from contextlib import closing
import json, sys, tempfile, unittest
from datetime import date
from pathlib import Path
APP = Path(__file__).resolve().parent.parent / 'planner'
sys.path.insert(0, str(APP))
import grids, lesson_library, library_browser, library_store
from planner import Store


class Monday(date):
    @classmethod
    def today(cls):
        return cls(2027, 2, 1)


class LessonLibraryPage(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        library_store.configure(folder.name)
        self.addCleanup(library_store.configure, tempfile.gettempdir() + '/no-libraries-here')
        fixture = json.loads((Path(__file__).parent / 'fixtures' / 'nst6-library.json').read_text())
        library_store.install(fixture, library_store.review(fixture)['receipt'])
        self.addCleanup(setattr, library_browser, 'date', date)
        library_browser.date = Monday
        self.store = Store(Path(folder.name) / 'p.sqlite3', json.loads((APP / 'seed.json').read_text()))
        self.store.initialize()
        self.store.change('add-class', {'name': '6A', 'teaches': ['NST']})
        grid = grids.empty()
        for day in range(4):
            grid['A'][day][0] = grid['A'][day][1] = grid['B'][day][0] = grid['B'][day][1] = '6A-NST'
        planner = self.store.snapshot()
        self.store.change('timetables', {'revision': planner.timetable['revision'], 'classes': {'6A': grid}, 'class_group': '6A'})
        self.page = library_browser.overview(self.store)
        self.library = self.page['library']
        self.code = self.page['classes'][0]['code']
        self.lessons = [l for l in self.library['lessons'] if l['term'] == 1]

    def test_overview_lists_the_library_and_its_class(self):
        self.assertEqual([l['id'] for l in self.page['libraries']], [self.library['id']])
        self.assertEqual(self.page['classes'][0]['group'], '6A')
        self.assertEqual(self.page['planned'], {})

    def test_an_edit_is_used_in_plans_and_can_be_switched_and_removed(self):
        lesson = self.lessons[0]
        edited = dict(lesson, title='My own opening lesson', homework='Read page one')
        library_browser.save_edit(self.store, dict(id=lesson['id'], action='save', lesson=edited))
        p = self.store.snapshot()
        self.assertEqual(library_browser.effective(p, lesson['id'])['title'], 'My own opening lesson')
        self.assertIn(lesson['id'], library_browser.overview(self.store)['edits'])
        library_browser.save_edit(self.store, dict(id=lesson['id'], action='use', use='original'))
        self.assertEqual(library_browser.effective(self.store.snapshot(), lesson['id'])['title'], lesson['title'])
        library_browser.save_edit(self.store, dict(id=lesson['id'], action='remove'))
        self.assertNotIn(lesson['id'], self.store.snapshot().data['library_edits'])
        with self.assertRaises(ValueError):
            library_browser.save_edit(self.store, dict(id=lesson['id'], action='save', lesson=dict(edited, title='')))

    def test_edits_cannot_go_through_the_general_change_route(self):
        with self.assertRaises(ValueError):
            self.store.snapshot().validate_change('library_edits', {'id': self.lessons[0]['id']})

    def test_ticked_lessons_go_to_the_next_free_periods_from_today(self):
        ids = [l['id'] for l in self.lessons[:3]]
        request = dict(code=self.code, library=self.library['id'], lessons=list(reversed(ids)))
        preview = library_browser.add_preview(self.store, request)
        self.assertEqual([r['lesson'] for r in preview['rows']], ids)
        self.assertTrue(all(r['date'] >= '2027-02-01' for r in preview['rows']))
        self.assertEqual(preview['rows'][0]['date'], '2027-02-01')
        library_browser.add_apply(self.store, dict(request=request, receipt=preview['receipt']))
        planned = library_browser.overview(self.store)['planned']
        self.assertEqual(sorted(planned), sorted(ids))
        again = library_browser.add_preview(self.store, request)
        self.assertEqual((again['rows'], len(again['skipped'])), ([], 3))

    def test_a_changed_plan_needs_a_new_preview(self):
        request = dict(code=self.code, library=self.library['id'], lessons=[self.lessons[0]['id']])
        preview = library_browser.add_preview(self.store, request)
        library_browser.add_apply(self.store, dict(request=request, receipt=preview['receipt']))
        with self.assertRaises(ValueError):
            library_browser.add_apply(self.store, dict(request=request, receipt=preview['receipt']))

    def test_a_topic_alone_makes_an_incomplete_plan_that_a_lesson_can_fill(self):
        term = lesson_library.overview(self.store, self.code, 1)
        slot = next(s for s in lesson_library.term_slots(self.store.snapshot(), self.code, 1) if s['date'] >= '2027-02-01')
        module = term['modules'][0]
        section = module['sections'][0]
        lesson_library.set_topic(self.store, dict(code=self.code, term=1, id=slot['id'], module=module['id'], section=section['id']))
        plan = self.store.snapshot().data['plans'][slot['id']]
        self.assertTrue(library_browser._empty(plan))
        self.assertEqual(plan['weekly_topic'], section['title'][:50])
        preview = library_browser.add_preview(self.store, dict(code=self.code, library=self.library['id'], lessons=[self.lessons[0]['id']]))
        self.assertEqual(preview['rows'][0]['date'], slot['date'])
        lesson_library.set_topic(self.store, dict(code=self.code, term=1, id=slot['id'], module='', section='', topic=''))
        self.assertNotIn(slot['id'], self.store.snapshot().data['plans'])

    def test_a_saved_plan_without_a_library_link_still_shows_its_topic(self):
        term = lesson_library.overview(self.store, self.code, 1)
        slot = next(s for s in lesson_library.term_slots(self.store.snapshot(), self.code, 1) if s['date'] >= '2027-02-01')
        lesson = next(l for m in term['modules'] for x in m['sections'] for l in x['lessons'])
        self.store.change('plans', {'id': slot['id'], 'title': lesson['title'].upper(), 'topic': '', 'status': 'Planned'})
        period = next(x for x in lesson_library.overview(self.store, self.code, 1)['periods'] if x['id'] == slot['id'])
        module = next(m for m in term['modules'] if any(l['id'] == lesson['id'] for x in m['sections'] for l in x['lessons']))
        self.assertEqual(period['plan']['module'], module['id'])
        self.assertTrue(period['plan']['section'])

    def test_a_plan_pointing_at_an_old_library_topic_still_shows_its_topic(self):
        term = lesson_library.overview(self.store, self.code, 1)
        slot = next(s for s in lesson_library.term_slots(self.store.snapshot(), self.code, 1) if s['date'] >= '2027-02-01')
        module = term['modules'][0]
        lesson = module['sections'][0]['lessons'][0]
        with closing(self.store.connect()) as conn, conn:  # saved by an older library revision, so saved directly
            self.store.put(conn, 'plans', {'id': slot['id'], 'title': lesson['title'], 'topic': '', 'status': 'Planned',
                                           'library_module': 'OLD-TOPIC', 'library_section': 'OLD-SECTION'})
        period = next(x for x in lesson_library.overview(self.store, self.code, 1)['periods'] if x['id'] == slot['id'])
        self.assertEqual(period['plan']['module'], module['id'])


if __name__ == '__main__':
    unittest.main()
