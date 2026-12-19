# Test case
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from src.tasks.mixin.battle_mixin import GLOBAL_LV_SLOT_X, BattleMixin


def make_task(*, settlement=False, in_combat=False, bar=-1, lv_scores=(0, 0, 0, 0), hud=True):
    """Fake screen: lv_scores are template scores per portrait slot."""

    def find_one(_feature, *, threshold, box, **_kwargs):
        return lv_scores[box] if lv_scores[box] >= threshold else None

    slots = {round(x - 0.006, 4): index for index, x in enumerate(GLOBAL_LV_SLOT_X)}
    task = SimpleNamespace(
        is_battle_settlement=Mock(return_value=settlement),
        in_combat=Mock(return_value=in_combat),
        get_skill_bar_count=Mock(return_value=bar),
        ocr_lv=Mock(return_value=False),
        has_team_hud=Mock(return_value=hud),
        make_hsv_isolator=Mock(),
        box_of_screen=lambda x, *_args: slots[round(x, 4)],
        find_one=find_one,
        active_time=Mock(return_value=100.0),
        log_info=Mock(),
        log_debug=Mock(),
        ULT_EXIT_DELAY=BattleMixin.ULT_EXIT_DELAY,
        _last_ult_release_time=0,
        _squad_hud_absent_since=None,
    )
    for name in ("settlement_confirmed", "has_global_lv_labels"):
        setattr(task, name, getattr(BattleMixin, name).__get__(task))
    return task


class TestBattleExitDetection(unittest.TestCase):
    def check(self, **kwargs):
        return BattleMixin._check_single_exit_condition(make_task(**kwargs))

    def test_global_lv_labels_end_a_finished_battle(self):
        # Scores measured on Global frames where the script kept attacking after victory.
        self.assertTrue(self.check(bar=-1, lv_scores=(0.55, 0.58, 0.46, 0.38)))
        self.assertTrue(self.check(bar=0, lv_scores=(0.60, 0.58, 0.51, 0.38)))

    def test_live_combat_scores_do_not_end_battle(self):
        self.assertFalse(self.check(in_combat=True, bar=3, lv_scores=(0.28, 0.32, 0.24, 0.31)))

    def test_lv_labels_are_ignored_while_skill_bar_is_visible(self):
        self.assertFalse(self.check(in_combat=True, bar=1, lv_scores=(0.6, 0.6, 0.6, 0.6)))

    def test_single_label_match_is_not_enough(self):
        self.assertFalse(self.check(bar=0, lv_scores=(0.6, 0.3, 0.3, 0.3)))

    def test_settlement_match_during_combat_is_rejected(self):
        self.assertFalse(self.check(settlement=True, in_combat=True, bar=3))

    def test_real_settlement_still_ends_battle(self):
        self.assertTrue(self.check(settlement=True, in_combat=False, hud=False))


if __name__ == "__main__":
    unittest.main()
