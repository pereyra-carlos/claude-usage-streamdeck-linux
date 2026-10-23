import sys
import os

from src.backend.PluginManager.PluginBase import PluginBase
from src.backend.PluginManager.ActionHolder import ActionHolder
from src.backend.DeckManagement.InputIdentifier import Input
from src.backend.PluginManager.ActionInputSupport import ActionInputSupport

sys.path.append(os.path.dirname(__file__))

from actions.SessionUsage.SessionUsage_v3 import SessionUsage
from actions.WeeklyUsage.WeeklyUsage_v3 import WeeklyUsage


class ClaudeUsage(PluginBase):
    def __init__(self):
        self.PLUGIN_NAME = "Claude Usage"
        self.GITHUB_REPO = "https://github.com/pereyra-carlos/claude-usage-streamdeck-linux"
        super().__init__()

        self.session_holder = ActionHolder(
            plugin_base=self,
            action_base=SessionUsage,
            action_id_suffix="SessionUsage",
            action_name="Claude Session Usage",
            action_support={
                Input.Key: ActionInputSupport.SUPPORTED,
                Input.Dial: ActionInputSupport.UNSUPPORTED,
                Input.Touchscreen: ActionInputSupport.UNSUPPORTED,
            },
        )
        self.add_action_holder(self.session_holder)

        self.weekly_holder = ActionHolder(
            plugin_base=self,
            action_base=WeeklyUsage,
            action_id_suffix="WeeklyUsage",
            action_name="Claude Weekly Usage",
            action_support={
                Input.Key: ActionInputSupport.SUPPORTED,
                Input.Dial: ActionInputSupport.UNSUPPORTED,
                Input.Touchscreen: ActionInputSupport.UNSUPPORTED,
            },
        )
        self.add_action_holder(self.weekly_holder)

        self.register(
            plugin_name="Claude Usage",
            github_repo="https://github.com/pereyra-carlos/claude-usage-streamdeck-linux",
            plugin_version="1.1.0",
            app_version="1.0.0-alpha",
        )
