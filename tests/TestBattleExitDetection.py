# Test case
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from src.tasks.mixin.battle_mixin import BattleMixin


def make_task(*, settlement=False, bar=-1, lv=False, hud=True):
    task = SimpleNamespace(
        is_battle_settlement=Mock(return_value=settlement),
        get_skill_bar_count=Mock(return_value=bar),
        ocr_lv=Mock(return_value=lv),
        in_team=Mock(return_value=True),
        has_team_hud=Mock(return_value=hud),
        active_time=Mock(return_value=100.0),
        log_info=Mock(),
        log_debug=Mock(),
        ULT_EXIT_DELAY=BattleMixin.ULT_EXIT_DELAY,
        _last_ult_release_time=0,
        _squad_hud_absent_since=None,
    )
    for name in ("settlement_confirmed", "in_combat"):
        setattr(task, name, getattr(BattleMixin, name).__get__(task))
    return task


class TestBattleExitDetection(unittest.TestCase):
    def check(self, **kwargs):
        return BattleMixin._check_single_exit_condition(make_task(**kwargs))

    def test_level_label_ends_battle_even_with_full_skill_bar(self):
        # The skill bar stays full after victory, so it must not hide the level label.
        self.assertTrue(self.check(bar=3, lv=True))

    def test_finished_battle_is_not_entered_again(self):
        self.assertFalse(make_task(bar=3, lv=True).in_combat())
        self.assertTrue(make_task(bar=3).in_combat())

    def test_settlement_after_victory_is_accepted_with_full_skill_bar(self):
        self.assertTrue(make_task(settlement=True, bar=3, lv=True).settlement_confirmed())

    def test_settlement_match_during_combat_is_rejected(self):
        self.assertFalse(self.check(settlement=True, bar=3))

    def test_live_combat_does_not_end_battle(self):
        self.assertFalse(self.check(bar=3))
        self.assertFalse(self.check(bar=0))


if __name__ == "__main__":
    unittest.main()
