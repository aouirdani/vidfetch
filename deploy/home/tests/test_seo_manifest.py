import copy
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import seo_manifest as policy
from common import KitError


class SignedSEOContract(unittest.TestCase):
    def setUp(self):
        self.reference = policy.from_release(Path(policy.BASELINE))
        self.candidate = copy.deepcopy(self.reference)
        self.candidate["release"] = "1" * 40
        excluded = {"https://vidfetch.app" + path for path in policy.LOT1_NOINDEX}
        for path, state in self.candidate["pages"].items():
            if path in policy.LOT1_NOINDEX:
                state.update(sitemap=False, robots=["noindex, follow"], adsense=[], hreflang={})
            else:
                state["hreflang"] = {lang: target for lang, target in state["hreflang"].items() if target not in excluded}

    def test_explicit_lot_1_transition_keeps_each_old_public_url(self):
        policy.validate(self.candidate, self.candidate["release"])
        policy.check_transition(self.reference, self.candidate)
        self.assertEqual(len(self.candidate["pages"]), 154)
        self.assertEqual(sum(page["sitemap"] for page in self.candidate["pages"].values()), 147)
        self.candidate["pages"].pop("/contact")
        with self.assertRaisesRegex(KitError, "précédemment"):
            policy.check_transition(self.reference, self.candidate)

    def test_changed_robots_or_ads_cannot_be_authorized_by_the_manifest(self):
        for path in policy.INVARIANT_ASSETS:
            with self.subTest(path=path):
                bad = copy.deepcopy(self.candidate)
                bad["assets"][path] = "0" * 64
                with self.assertRaisesRegex(KitError, "octet pour octet"):
                    policy.check_transition(self.reference, bad)

    def test_required_metadata_and_status_cannot_be_overridden(self):
        for path, fields in [
            ("/", {"adsense": []}), ("/fr", {"sitemap": False}),
            ("/contact", {"robots": ["noindex, follow"]}), ("/copyright", {"status": 404}),
        ]:
            with self.subTest(path=path, fields=fields):
                bad = copy.deepcopy(self.candidate)
                bad["pages"][path].update(fields)
                with self.assertRaises(KitError):
                    policy.validate(bad, bad["release"])

    def test_an_extra_noindex_cannot_enter_the_initial_transition(self):
        self.candidate["pages"]["/contact"]["sitemap"] = False
        with self.assertRaisesRegex(KitError, "sept index"):
            policy.check_transition(self.reference, self.candidate)

    def test_initial_noindex_allowlist_matches_reviewed_lot(self):
        fixture = Path(__file__).resolve().parents[3] / "tests/fixtures/adsense-lot1.json"
        declared = json.loads(fixture.read_text())
        self.assertEqual(set(declared["noindexGuideIndexes"]), policy.LOT1_NOINDEX)
