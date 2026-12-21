# Test case
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from src.tasks.onetime.MailTask import MailTask


def make_task(opened, in_world=True):
    return SimpleNamespace(
        press_key=Mock(),
        wait_ocr=Mock(side_effect=opened),
        in_world=Mock(return_value=in_world),
        box_of_screen=Mock(),
        log_info=Mock(),
    )


class TestMailboxOpening(unittest.TestCase):
    def test_opens_on_first_press(self):
        task = make_task([["Mailbox"]])
        self.assertTrue(MailTask._open_english_mailbox(task))
        task.press_key.assert_called_once_with("k")

    def test_dropped_key_is_pressed_again(self):
        task = make_task([None, ["Mailbox"]])
        self.assertTrue(MailTask._open_english_mailbox(task))
        self.assertEqual(task.press_key.call_count, 2)

    def test_gives_up_after_three_presses(self):
        task = make_task([None, None, None])
        self.assertFalse(MailTask._open_english_mailbox(task))
        self.assertEqual(task.press_key.call_count, 3)

    def test_does_not_press_again_when_a_menu_is_open(self):
        task = make_task([None], in_world=False)
        self.assertFalse(MailTask._open_english_mailbox(task))
        task.press_key.assert_called_once_with("k")


if __name__ == "__main__":
    unittest.main()
