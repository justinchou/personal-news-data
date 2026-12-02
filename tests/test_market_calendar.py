import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from livedata import market_calendar as mc

BJ = ZoneInfo("Asia/Shanghai")


def bj(*a):
    return datetime(*a, tzinfo=BJ)


class T(unittest.TestCase):
    def test_us_dst_shift_in_beijing_time(self):
        self.assertEqual(mc.status("us_equity", bj(2026, 1, 12, 20, 0))["next_open"]["bj"], "2026-01-12 22:30")  # EST
        self.assertEqual(mc.status("us_equity", bj(2026, 7, 13, 20, 0))["next_open"]["bj"], "2026-07-13 21:30")  # EDT
        self.assertTrue(mc.status("us_equity", bj(2026, 7, 13, 22, 0))["open"])

    def test_us_holiday_and_early_close(self):
        self.assertFalse(mc.status("us_equity", bj(2026, 11, 26, 23, 0))["open"])  # Thanksgiving
        s = mc.status("us_equity", bj(2026, 11, 27, 23, 0))
        self.assertTrue(s["open"])
        self.assertEqual(s["next_close"]["bj"], "2026-11-28 02:00")  # 13:00 ET early close

    def test_cn_lunch_break_and_holiday(self):
        self.assertTrue(mc.status("cn_equity", bj(2026, 11, 17, 10, 0))["open"])
        lunch = mc.status("cn_equity", bj(2026, 11, 17, 12, 0))
        self.assertFalse(lunch["open"])
        self.assertEqual(lunch["next_open"]["bj"], "2026-11-17 13:00")
        self.assertFalse(mc.status("cn_equity", bj(2026, 10, 5, 10, 0))["open"])  # 国庆
        self.assertEqual(mc.status("cn_equity", bj(2026, 10, 5, 10, 0))["next_open"]["bj"], "2026-10-08 09:30")

    def test_hk_full_and_half_day(self):
        self.assertTrue(mc.status("hk_equity", bj(2026, 11, 17, 12, 30))["open"])  # extended morning session
        self.assertFalse(mc.status("hk_equity", bj(2026, 12, 24, 13, 0))["open"])  # half day
        self.assertFalse(mc.status("hk_equity", bj(2026, 10, 19, 10, 0))["open"])  # Chung Yeung holiday

    def test_globex_weekend_and_daily_break(self):
        self.assertFalse(mc.status("cme_globex", bj(2026, 11, 21, 12, 0))["open"])  # Saturday
        self.assertFalse(mc.status("cme_globex", bj(2026, 11, 17, 6, 30))["open"])  # 17:30 ET break
        self.assertTrue(mc.status("cme_globex", bj(2026, 11, 17, 7, 30))["open"])
        sun = mc.status("cme_globex", bj(2026, 11, 22, 12, 0))
        self.assertEqual(sun["next_open"]["bj"], "2026-11-23 07:00")  # Sun 18:00 ET

    def test_crypto_always_open(self):
        self.assertTrue(mc.status("crypto", bj(2026, 11, 21, 3, 0))["open"])

    def test_calendar_validity_flag(self):
        self.assertTrue(mc.status("cn_equity", bj(2026, 12, 1, 10, 0))["calendar_valid"])
        self.assertFalse(mc.status("cn_equity", bj(2027, 1, 4, 10, 0))["calendar_valid"])

    def test_us_23x5_starts_sunday_evening(self):
        # Still regular hours only on the Friday before the switch.
        pre = mc.status("us_equity", bj(2026, 12, 4, 10, 30))  # Fri 21:30 ET Nov? Dec 4 10:30 BJ = Dec 3 21:30 ET Thursday overnight — before switch, closed
        self.assertFalse(pre["open"])
        fri_ah = mc.status("us_equity", bj(2026, 12, 5, 6, 0))  # Sat 17:00 ET Dec 4? Dec 5 06:00 BJ = Dec 4 17:00 ET Friday after official close
        self.assertFalse(fri_ah["open"])
        # First 23×5 open: Sun 2026-12-06 21:00 ET = Mon 10:00 BJ
        self.assertFalse(mc.status("us_equity", bj(2026, 12, 7, 9, 59))["open"])
        first = mc.status("us_equity", bj(2026, 12, 7, 10, 0))
        self.assertTrue(first["open"])
        # Overnight / pre-market / regular / after-hours, then the daily halt.
        self.assertTrue(mc.status("us_equity", bj(2026, 12, 7, 16, 0))["open"])   # night session
        self.assertTrue(mc.status("us_equity", bj(2026, 12, 7, 18, 0))["open"])   # pre-market
        self.assertTrue(mc.status("us_equity", bj(2026, 12, 7, 23, 0))["open"])   # regular
        self.assertTrue(mc.status("us_equity", bj(2026, 12, 8, 7, 0))["open"])    # after-hours
        halt = mc.status("us_equity", bj(2026, 12, 8, 9, 30))  # Mon 20:30 ET halt
        self.assertFalse(halt["open"])
        self.assertEqual(halt["next_open"]["bj"], "2026-12-08 10:00")
        self.assertTrue(mc.status("us_equity", bj(2026, 12, 8, 10, 0))["open"])
        # Friday 20:00 ET close = Sat 09:00 BJ; Saturday stays shut until Sunday night.
        self.assertTrue(mc.status("us_equity", bj(2026, 12, 12, 8, 59))["open"])
        fri_close = mc.status("us_equity", bj(2026, 12, 12, 9, 0))
        self.assertFalse(fri_close["open"])
        self.assertEqual(fri_close["next_open"]["bj"], "2026-12-14 10:00")  # Sun 21:00 ET
        self.assertFalse(mc.status("us_equity", bj(2026, 12, 13, 15, 0))["open"])

    def test_us_23x5_dst_and_holiday_session_day(self):
        # July 2027 is after the switch, EDT = UTC-4 → Beijing is +12h.
        self.assertFalse(mc.status("us_equity", bj(2027, 7, 12, 8, 59))["open"])  # before Sun 21:00 EDT
        self.assertTrue(mc.status("us_equity", bj(2027, 7, 12, 9, 0))["open"])
        halt = mc.status("us_equity", bj(2027, 7, 13, 8, 30))  # Mon 20:30 EDT
        self.assertFalse(halt["open"])
        self.assertEqual(halt["next_open"]["bj"], "2027-07-13 09:00")
        # Christmas 2026 is a Friday. Thu 21:00 ET belongs to Friday → closed.
        # Wed 21:00 ET belongs to Thursday (early-close trading day) → open.
        self.assertTrue(mc.status("us_equity", bj(2026, 12, 24, 10, 30))["open"])
        self.assertFalse(mc.status("us_equity", bj(2026, 12, 25, 10, 30))["open"])  # Thu night / Fri session
        self.assertFalse(mc.status("us_equity", bj(2026, 12, 25, 23, 0))["open"])
        # Holiday night can still open for the next session (day after Thanksgiving 2027 is an early-close Friday).
        self.assertFalse(mc.status("us_equity", bj(2027, 11, 25, 10, 30))["open"])  # Wed night → Thanksgiving
        thu_night = mc.status("us_equity", bj(2027, 11, 26, 10, 30))  # Thanksgiving 21:00 ET → Friday
        self.assertTrue(thu_night["open"])

    def test_us_23x5_refresh_covers_night_and_skips_halt(self):
        night = bj(2026, 12, 7, 10, 30)
        self.assertTrue(mc.should_fetch("us_equity", night, None))
        self.assertFalse(mc.should_fetch("us_equity", night, bj(2026, 12, 7, 10, 25)))
        self.assertTrue(mc.should_fetch("us_equity", night, bj(2026, 12, 7, 10, 20)))
        # 09:00–10:00 BJ halt is not an open session; only the one post-close catch-up is due.
        halt = bj(2026, 12, 8, 9, 30)
        self.assertFalse(mc.status("us_equity", halt)["open"])
        self.assertTrue(mc.should_fetch("us_equity", halt, bj(2026, 12, 8, 8, 50)))  # no post-close fetch yet
        self.assertFalse(mc.should_fetch("us_equity", halt, bj(2026, 12, 8, 9, 20)))  # already caught up after 20:00 ET

    def test_tiered_should_fetch(self):
        t = bj(2026, 11, 17, 10, 0)
        self.assertTrue(mc.should_fetch("cn_equity", t, None))
        self.assertFalse(mc.should_fetch("cn_equity", t, bj(2026, 11, 17, 9, 55)))
        self.assertTrue(mc.should_fetch("cn_equity", t, bj(2026, 11, 17, 9, 50)))
        self.assertTrue(mc.should_fetch("cn_equity", t, bj(2026, 11, 17, 9, 51, 30)))  # late cron start tolerated
        self.assertFalse(mc.should_fetch("crypto", t, bj(2026, 11, 17, 9, 55)))  # 10 minutes, 24/7
        self.assertTrue(mc.should_fetch("crypto", bj(2026, 11, 21, 3, 0), bj(2026, 11, 21, 2, 50)))  # Saturday night too
        self.assertTrue(mc.should_fetch("cn_equity", bj(2026, 11, 17, 15, 16), bj(2026, 11, 17, 14, 59)))  # once after close
        self.assertFalse(mc.should_fetch("cn_equity", bj(2026, 11, 17, 18, 0), bj(2026, 11, 17, 15, 16)))
        self.assertFalse(mc.should_fetch("cn_equity", bj(2026, 11, 21, 10, 0), bj(2026, 11, 20, 15, 16)))  # weekend


if __name__ == "__main__":
    unittest.main()
