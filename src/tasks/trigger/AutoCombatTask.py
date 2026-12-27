import sys
from contextlib import contextmanager
from threading import Lock

from ok import BaseTask, Logger, TaskDisabledException, TriggerTask

from src.data.combat_observation import EnemyPresence
from src.icons import Icons
from src.image.enemy_health_probe import KEY_SAVE_ENEMY_PRESENCE_FRAMES
from src.tasks.mixin.battle_mixin import BattleMixin
from src.tasks.onetime.AutoCombatLogic import AutoCombatLogic

logger = Logger.get_logger(__name__)


# 自动战斗主逻辑独立类


# 原有任务类调用独立逻辑
class AutoCombatTask(BattleMixin, TriggerTask):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "自动战斗"
        self.description = "自动检测战斗开始和结束，使用说明参见选项"
        self.icon = Icons.Battle

        self.default_config.update(
            {
                KEY_SAVE_ENEMY_PRESENCE_FRAMES: False,
            }
        )
        self.config_description.update(
            {
                KEY_SAVE_ENEMY_PRESENCE_FRAMES: (
                    "保存每一次敌人存在检测使用的当前帧，并在图片上绘制本次实际扫描区域、"
                    "命中的血条像素框和最终判定状态。每张 PNG 会生成一个完全同 stem 的"
                    " .inform.json，记录每个扫描区域的 hit/miss 和精确像素坐标；"
                    "文件保存在 screenshots/enemy_presence。用于排查误检，开启后会快速产生大量文件。"
                ),
            }
        )

        self._combat_logic = AutoCombatLogic(self)
        self._awaiting_clear_combat_hud = False
        self._combat_hud_clear_since = None
        self._candidate_since = None

        self._hotkey_listener = None
        self._hotkey_lock = Lock()
        self._combat_owner = None
        self._combat_aborted = False
        self._resume_after_stop = False

    def on_create(self):
        super().on_create()
        if sys.platform != "win32" or self._hotkey_listener is not None:
            return

        try:
            from pynput.keyboard import GlobalHotKeys

            self._hotkey_listener = GlobalHotKeys(
                {"<alt>+a": self._toggle_from_hotkey},
                win32_event_filter=self._physical_key_only,
            )
            self._hotkey_listener.start()
        except (ImportError, OSError):
            self._hotkey_listener = None
            logger.exception("Could not start the Alt+A combat shortcut")

    def on_destroy(self):
        listener, self._hotkey_listener = self._hotkey_listener, None
        if listener is not None:
            listener.stop()
        super().on_destroy()

    @staticmethod
    def _physical_key_only(_message, data):
        return not data.flags & 0x10  # LLKHF_INJECTED

    @contextmanager
    def combat_hotkey_scope(self, owner):
        with self._hotkey_lock:
            self._combat_owner = owner
        try:
            yield
        finally:
            with self._hotkey_lock:
                aborted = self._combat_aborted
                self._combat_owner = None
                self._combat_aborted = False
                resume, self._resume_after_stop = self._resume_after_stop, False
                if resume and not self.exit_is_set():
                    self._resume_from_hotkey()
        if aborted:
            raise TaskDisabledException()

    def _toggle_from_hotkey(self):
        if self.exit_is_set():
            return
        with self._hotkey_lock:
            if self._combat_aborted:
                # Let the active combat loop unwind before enabling it again.
                self._resume_after_stop = not self._resume_after_stop
                return

            owner = self._combat_owner
            if owner is not None and self.executor.current_task is owner:
                self._combat_aborted = True
                BaseTask.disable(self)
                if owner is not self:
                    owner.disable()
                    owner.unpause()
                self.log_info("Alt+A pressed. Automated combat stopped for manual control.")
                return

            window = self.executor.device_manager.hwnd_window
            if window is None or not window.is_foreground():
                return
            if self.enabled:
                BaseTask.disable(self)
                self.log_info("Alt+A pressed. AutoCombat stopped for this session.")
            else:
                self._resume_from_hotkey()

    def _resume_from_hotkey(self):
        self._awaiting_clear_combat_hud = False
        self._combat_hud_clear_since = None
        self._candidate_since = None
        BaseTask.enable(self)
        self.log_info("Alt+A pressed. AutoCombat enabled for this session.")

    def run(self):
        self.check_resolution()
        if self.settlement_confirmed():
            self._candidate_since = None
            self._combat_hud_clear_since = None
            self.sleep(0.5)
            return

        now = self.active_time()
        if not self.in_combat():
            self._candidate_since = None
            if self._awaiting_clear_combat_hud:
                if self._combat_hud_clear_since is None:
                    self._combat_hud_clear_since = now
                elif now - self._combat_hud_clear_since >= 0.75:
                    self._awaiting_clear_combat_hud = False
            self.sleep(0.25)
            return

        self._combat_hud_clear_since = None
        if self._candidate_since is None:
            self._candidate_since = now
            self.log_info("Combat HUD detected. Checking for enemy HP.")
        if self.probe_enemy_presence() == EnemyPresence.PRESENT:
            self.log_info("Enemy HP confirmed. Starting AutoCombat.")
        elif self._awaiting_clear_combat_hud or now - self._candidate_since < 5:
            # Keep scanning even if the arena never removes the team HUD.
            self.sleep(0.15)
            return
        else:
            # Preserve entry for enemies with unreadable bars after a stable HUD.
            self.log_info("Stable combat HUD for 5s. Starting without confirmed enemy HP.")

        self._candidate_since = None
        self._awaiting_clear_combat_hud = False
        if self._combat_logic.run():
            self._awaiting_clear_combat_hud = True
