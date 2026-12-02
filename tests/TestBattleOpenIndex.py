import unittest
from unittest.mock import Mock

from src.tasks.onetime.BattleTask import BattleTask


class TestBattleOpenIndex(unittest.TestCase):
    def make_task(self, results):
        task = Mock()
        task.OPEN_INDEX_ATTEMPTS = BattleTask.OPEN_INDEX_ATTEMPTS
        task.wait_click_ocr.side_effect = results
        return task

    def test_opens_on_first_press(self):
        task = self.make_task([object()])
        self.assertTrue(BattleTask._open_index(task))
        task.press_key.assert_called_once_with("f8")

    def test_retries_when_f8_is_lost(self):
        task = self.make_task([None, object()])
        self.assertTrue(BattleTask._open_index(task))
        self.assertEqual(task.press_key.call_count, 2)
        self.assertEqual(task.ensure_main.call_count, 2)

    def test_reports_failure_after_all_attempts(self):
        task = self.make_task([None] * BattleTask.OPEN_INDEX_ATTEMPTS)
        self.assertFalse(BattleTask._open_index(task))
        self.assertEqual(task.press_key.call_count, BattleTask.OPEN_INDEX_ATTEMPTS)


if __name__ == "__main__":
    unittest.main()
