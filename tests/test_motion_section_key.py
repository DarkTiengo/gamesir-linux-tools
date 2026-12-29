"""#111: the Motion page names its section to the back end ("Aim" / "Tilt").
That name is a key, not a label: when it went through qsTranslate, French,
Spanish, Portuguese and German sent "Visée", "Puntería", ... which the back end
didn't know, so every Motion edit was silently dropped in those languages."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtGui import QGuiApplication

PAGE = os.path.join(ROOT, 'qml', 'App', 'MotionPage.qml')


class MotionSectionKeyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QGuiApplication.instance() or QGuiApplication([])
        with open(PAGE, encoding='utf-8') as f:
            cls.qml = f.read()

    def test_the_section_key_is_not_translated(self):
        m = re.search(r'property string section:(.*)', self.qml)
        self.assertIsNotNone(m, 'MotionPage.qml no longer has a section property')
        self.assertNotIn('qsTr', m.group(1))
        self.assertEqual(sorted(re.findall(r'"(\w+)"', m.group(1))), ['Aim', 'Tilt'])

    def test_the_back_end_knows_both_keys(self):
        import controller_profile as profiles
        from vendors.gamesir import motion
        names = set()
        for p in vars(profiles).values():
            mp = getattr(p, 'motion', None) if isinstance(p, profiles.ControllerProfile) else None
            if mp:
                names |= {n for n, _off in motion.sections(mp)}
        self.assertTrue(names, 'no controller with motion found')
        self.assertLessEqual(names, {'Aim', 'Tilt'})


if __name__ == '__main__':
    unittest.main()
