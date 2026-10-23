import sys, os
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "SessionUsage"))
from SessionUsage_v3 import SessionUsage


class WeeklyUsage(SessionUsage):
    SECTION = "weekly"
    LABEL = "Weekly"
    WEEKLY = True
