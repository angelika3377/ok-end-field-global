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


class TestGatherListRecovery(unittest.TestCase):
    def make_task(self, still_open):
        task = Mock()
        task.GATHER_LIST_REOPEN_ATTEMPTS = BattleTask.GATHER_LIST_REOPEN_ATTEMPTS
        task._gather_list_reopen_count = 0
        task.wait_ocr.return_value = object() if still_open else None
        task._open_index.return_value = True
        task.wait_click_ocr.return_value = object()
        return task

    def test_list_still_open_needs_no_recovery(self):
        task = self.make_task(still_open=True)
        self.assertTrue(BattleTask._gather_list_still_open(task, "Alluvium", "box"))
        task._open_index.assert_not_called()

    def test_page_drift_reopens_index_and_category(self):
        task = self.make_task(still_open=False)
        self.assertTrue(BattleTask._gather_list_still_open(task, "Alluvium", "box"))
        task._open_index.assert_called_once()
        task.wait_click_ocr.assert_called_once()
        self.assertEqual(task._gather_list_reopen_count, 1)

    def test_gives_up_after_repeated_drift(self):
        task = self.make_task(still_open=False)
        task._gather_list_reopen_count = BattleTask.GATHER_LIST_REOPEN_ATTEMPTS
        self.assertFalse(BattleTask._gather_list_still_open(task, "Alluvium", "box"))
        task._open_index.assert_not_called()

    def test_stops_when_index_cannot_reopen(self):
        task = self.make_task(still_open=False)
        task._open_index.return_value = False
        self.assertFalse(BattleTask._gather_list_still_open(task, "Alluvium", "box"))
        task.wait_click_ocr.assert_not_called()


if __name__ == "__main__":
    unittest.main()
