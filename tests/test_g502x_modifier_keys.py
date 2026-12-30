"""G502 X: a modifier key on its own, and Profile cycle (#112)."""
import os
import sys
import tempfile
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PySide6.QtCore import QPointF, Qt, QUrl
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from vendors.logitech import config, onboard


def label(raw):
    return config.friendly_binding(onboard.Button.decode(bytes(raw)))


class Records(unittest.TestCase):
    def test_a_lone_modifier_is_written_as_its_own_key(self):
        # what G HUB stores for a button that IS Left Shift: key 0xE1, no modifier bits
        for name, usage in (('leftctrl', 0xE0), ('leftshift', 0xE1), ('leftalt', 0xE2),
                            ('leftmeta', 0xE3), ('rightctrl', 0xE4), ('rightshift', 0xE5),
                            ('rightalt', 0xE6), ('rightmeta', 0xE7)):
            with self.subTest(name):
                b = config.binding_from_spec('key:' + name)
                self.assertEqual(b.encode(), bytes([0x80, 0x02, 0x00, usage]))

    def test_modifier_keys_are_named_not_hex(self):
        self.assertEqual(label([0x80, 0x02, 0x00, 0xE1]), 'Left Shift')
        self.assertEqual(label([0x80, 0x02, 0x00, 0xE0]), 'Left Ctrl')
        self.assertEqual(label([0x80, 0x02, 0x00, 0xE7]), 'Right Meta')
        # the same modifier bit set as well: still just the key
        self.assertEqual(label([0x80, 0x02, 0x02, 0xE1]), 'Left Shift')
        # another modifier with it still shows
        self.assertEqual(label([0x80, 0x02, 0x01, 0xE1]), 'Ctrl+Left Shift')
        # modifier bits and no key at all
        self.assertEqual(label([0x80, 0x02, 0x02, 0x00]), 'Shift')
        self.assertEqual(label([0x80, 0x02, 0x05, 0x00]), 'Ctrl+Alt')
        # ordinary keys are unchanged
        self.assertEqual(label([0x80, 0x02, 0x01, 0x06]), 'Ctrl+C')

    def test_profile_cycle_is_the_record_the_factory_profiles_hold(self):
        b = config.binding_from_spec('profile-cycle')
        self.assertEqual(b.encode(), bytes([0x90, 0x0A, 0x00, 0x00]))
        self.assertEqual(config.friendly_binding(b), 'Profile cycle')
        self.assertEqual(label([0x90, 0x0A, 0xFF, 0x00]), 'Profile cycle')


SOURCE = '''
import QtQuick
import App 1.0
Item {
    width: 900; height: 600
    property string got: ""
    MouseKeyPicker { active: true; modifierKeys: %s; onPicked: function (spec) { got = spec } }
}
'''


class PickerRow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def view(self, on):
        v = QQuickView()
        v.engine().addImportPath(os.path.join(ROOT, 'qml'))
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, 'T.qml')
            with open(path, 'w') as fh:
                fh.write(SOURCE % ('true' if on else 'false'))
            v.setSource(QUrl.fromLocalFile(path))
        self.assertEqual(v.errors(), [])
        v.show()
        self.app.processEvents()
        self.addCleanup(v.deleteLater)
        self.addCleanup(v.close)
        return v

    def find(self, v, text, item=None):
        item = item or v.contentItem()
        if item.property('text') == text and item.isVisible():
            return item
        for child in item.childItems():
            hit = self.find(v, text, child)
            if hit:
                return hit
        return None

    def click(self, v, text):
        item = self.find(v, text)
        self.assertIsNotNone(item, f'{text} is not on screen')
        QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier,
                         item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint())
        self.app.processEvents()

    def test_a_modifier_can_be_picked_on_its_own(self):
        v = self.view(True)
        self.click(v, 'Ctrl')                 # a toggle left on is ignored by the lone row
        self.click(v, 'L Shift')
        self.assertEqual(v.rootObject().property('got'), 'key:leftshift')

    def test_the_row_is_hidden_unless_asked_for(self):
        v = self.view(False)
        self.assertIsNone(self.find(v, 'L Shift'))


if __name__ == '__main__':
    unittest.main()
