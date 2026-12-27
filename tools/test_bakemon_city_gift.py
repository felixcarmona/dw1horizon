"""File City's Bakemon: Bakemon never speaks readable text (a Bakemon partner translates), and one Torn Tatter the first time, behind a story bit."""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "story/base/zones/file-city/s163-180-181-182/script.py").read_text()
TALK = SCRIPT.split("@bakemon.on_talk")[1].split("@shellmon.on_talk")[0]
LANGS = ("ca", "de", "es", "fr", "id", "it", "ja", "ours", "pt-br", "zh-hans", "zh-hant")


class BakemonCityGift(unittest.TestCase):
    def test_only_bakemon_partners_translate(self):
        self.assertIn("partner_type in (37, 157)", TALK)
        self.assertNotIn("107", TALK)
        self.assertNotIn("229", TALK)
        self.assertIn("raw.store_digimon_type(partner_type)", TALK)
        # Bakemon says his own line and the Tamer replies, with any partner; the partner's translation follows only for Bakemon
        self.assertNotIn("t5.u3", TALK)
        self.assertLess(TALK.index("say(t5.u0)"), TALK.index("tamer.say(t5.u1)"))
        self.assertLess(TALK.index("tamer.say(t5.u1)"), TALK.index("partner_type in (37, 157)"))
        translate = TALK[TALK.index("partner_type in (37, 157)"):TALK.index("if not bakemon_gift")]
        self.assertIn("tamer.say(t5.u2)", translate)

    def test_gift_text_is_bakemons_boo_and_the_tamer_translates_only_for_bakemon(self):
        gift = TALK[TALK.index("if not bakemon_gift.torn_tatter:"):]
        self.assertIn("\n        say(t5.u5)\n", gift)
        self.assertIn("if partner_type in (37, 157):\n            tamer.say(t5.u6)", gift)
        self.assertNotIn("else", gift)
        self.assertLess(gift.index("t5.u5"), gift.index("t5.u6"))
        self.assertLess(gift.index("t5.u6"), gift.index("t5.u4"))

    def test_gift_is_behind_the_flag(self):
        i = TALK.index("if not bakemon_gift.torn_tatter:")
        gift = TALK[i:]
        self.assertLess(gift.index("give(Item.TornTatter)"), gift.index("item_did_not_fit"))
        self.assertLess(gift.index("item_did_not_fit"), gift.index("bakemon_gift.torn_tatter.set()"))
        self.assertLess(gift.index("return"), gift.index(".set()"))
        self.assertLess(gift.index(".set()"), gift.index("t5.u4"))
        self.assertNotIn("city_resident_met.bakemon", gift)

    def test_flag_declared_once(self):
        names = (ROOT / "story/base/names.dws").read_text()
        self.assertEqual(len(re.findall(r"0x9041\b", names)), 1)
        self.assertIn("Next free: 0x9043", (ROOT / "story/mods/what-the-island-forgot/state.py").read_text())

    def test_texts_in_every_language(self):
        for lang in LANGS:
            d = json.loads((ROOT / f"text/{lang}/dialogue/file-city.json").read_text())
            for k in ("u4", "u5", "u6"):
                self.assertTrue(d.get(f"s163.sec5.{k}"), (lang, k))
            self.assertNotIn("s163.sec5.u3", d, lang)


if __name__ == "__main__":
    unittest.main()
