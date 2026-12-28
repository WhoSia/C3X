import unittest

import old_threat as W

NONE = {"status": "NEW", "sign": None}
STOOD, NEW = {"status": "STOOD", "sign": "TAKES"}, {"status": "NEW", "sign": "OPENED"}


def row(old=NONE, twin=NONE, control=NONE, yes=None):
    r = {"old": old, "twin": twin, "control": control, "elo": 2300, "found": "PUNISHES"}
    return {**r, "second_engine": {"asked": True, "yes": yes}} if yes is not None else r


class OldThreatStudyTests(unittest.TestCase):
    def test_a_real_threat(self):
        s = W.summary([row(STOOD, yes=True)] * 100 + [row()] * 400)
        self.assertEqual((s["specific"], s["STOOD"]["use"], s["STOOD"]["trust"], s["STOOD"]["human"]), ("SPECIFIC", "USEFUL", "TRUST", "MORE"))
        self.assertEqual((s["NEW"]["use"], s["NEW"]["trust"], s["NEW"]["human"]), ("RARE", "HOLD", "SAME"))

    def test_any_reply_would_have_done(self):
        s = W.summary([row(STOOD, STOOD, STOOD, yes=False)] * 100 + [row()] * 400)
        self.assertEqual((s["specific"], s["STOOD"]["trust"], s["STOOD"]["human"]), ("NOT_SPECIFIC", "NOT_TRUSTED", "SAME"))

    def test_a_status_without_a_sign_is_not_counted(self):
        s = W.summary([row({"status": "STOOD", "sign": None})] * 300 + [row(NEW)] * 200)
        self.assertEqual((s["STOOD"]["told"], s["NEW"]["told"], s["signs"]["STOOD None"]), (0, 200, 300))

    def test_small_samples_hold(self):
        s = W.summary([row(STOOD, yes=True)] * 399)
        self.assertEqual((s["specific"], s["STOOD"]["use"], s["STOOD"]["trust"], s["STOOD"]["human"]), ("HOLD",) * 4)


if __name__ == "__main__":
    unittest.main()
