import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pull
from common import KitError


class PullTest(unittest.TestCase):
    commit = "1" * 40

    def test_bad_checksum_does_not_invoke_the_signer(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(pull, "command") as command:
            archive = Path(folder) / "release.tgz"
            sums = Path(folder) / "release.sha256"
            archive.write_bytes(b"corrupt")
            sums.write_text(f"{'0' * 64}  {archive.name}\n")
            with self.assertRaisesRegex(KitError, "SHA-256"):
                pull.verify(archive, sums, Path(folder) / "provenance", self.commit)
            command.assert_not_called()

    def test_attestation_enforces_repo_workflow_ref_and_exact_commit_without_a_token(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(pull, "command") as command:
            archive = Path(folder) / "release.tgz"
            sums = Path(folder) / "release.sha256"
            archive.write_bytes(b"artifact")
            digest = pull.release.sha256(archive)
            sums.write_text(f"{digest}  {archive.name}\n")
            bundle = Path(folder) / "provenance"
            command.return_value = subprocess.CompletedProcess([], 1)
            with patch.dict(os.environ, {"GH_TOKEN": "fixture", "GITHUB_TOKEN": "fixture"}):
                with self.assertRaisesRegex(KitError, "Attestation"):
                    pull.verify(archive, sums, bundle, self.commit)
            args, kwargs = command.call_args
            self.assertEqual(args[4:], ("--bundle", bundle, "--repo", "aouirdani/vidfetch",
                                       "--signer-workflow", "aouirdani/vidfetch/.github/workflows/deploy.yml",
                                       "--source-ref", "refs/heads/main", "--source-digest", self.commit,
                                       "--deny-self-hosted-runners"))
            self.assertNotIn("GH_TOKEN", kwargs["env"])
            self.assertNotIn("GITHUB_TOKEN", kwargs["env"])

    def test_pull_does_not_unpack_or_promote_an_unverified_archive(self):
        with (tempfile.TemporaryDirectory() as folder, patch.object(pull, "PULL", Path(folder)),
              patch.object(pull, "PENDING", Path(folder) / "pending"), patch.object(pull.isolation, "assert_profile"),
              patch.object(pull.control, "engine_health"), patch.object(pull, "current_release", return_value=Path("previous")),
              patch.object(pull, "main_commit", return_value=self.commit), patch.object(pull, "fetch", return_value=True),
              patch.object(pull, "verify", side_effect=KitError("Attestation")),
              patch.object(pull.release, "unpack_release") as unpack, patch.object(pull, "promote") as promote):
            with self.assertRaisesRegex(KitError, "Attestation"):
                pull.pull()
            unpack.assert_not_called()
            promote.assert_not_called()

    def test_application_archive_refuses_an_operational_file(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder)
            archive = dest / "release.tgz"
            with tarfile.open(archive, "w:gz") as tar:
                member = tarfile.TarInfo("deploy/home/pull.py")
                member.size = 4
                tar.addfile(member, io.BytesIO(b"test"))
            with self.assertRaisesRegex(KitError, "hors application"):
                pull.release.unpack_release(archive, pull.release.sha256(archive), dest,
                                            expected_release=self.commit)
            self.assertEqual(list(dest.iterdir()), [archive])

    def test_failed_public_audit_rolls_back_the_candidate(self):
        with (tempfile.TemporaryDirectory() as folder, patch.object(pull, "PULL", Path(folder)),
              patch.object(pull, "PENDING", Path(folder) / "pending.json"), patch.object(pull, "RELEASES", Path(folder)),
              patch.object(pull, "restart") as restart, patch.object(pull.isolation, "assert_profile"),
              patch.object(pull.release, "activate") as switch, patch.object(pull.services, "snapshot"),
              patch.object(pull.services, "intact"), patch.object(pull.seo, "redirects", return_value={}),
              patch.object(pull.seo_manifest, "audit", side_effect=[None, KitError("Écart SEO")]) as audit):
            previous = Path(folder) / ("0" * 40)
            previous.mkdir()
            target = Path(folder) / self.commit
            with self.assertRaisesRegex(KitError, "Écart SEO"):
                pull.promote(target, previous, {})
            self.assertEqual([call.args for call in switch.call_args_list], [(target,), (previous,)])
            self.assertEqual([call.args for call in restart.call_args_list], [(target.name,), (previous.name,)])
            self.assertEqual([call.kwargs["local"] for call in audit.call_args_list], [True, False])
            self.assertFalse(pull.PENDING.exists())
            self.assertEqual(pull.load(Path(folder) / "rejected.json")["release"], target.name)

    def test_failed_ci_confirmation_rolls_back_after_both_origin_audits(self):
        with (tempfile.TemporaryDirectory() as folder, patch.object(pull, "PULL", Path(folder)),
              patch.object(pull, "PENDING", Path(folder) / "pending.json"), patch.object(pull, "RELEASES", Path(folder)),
              patch.object(pull, "restart"), patch.object(pull.isolation, "assert_profile"),
              patch.object(pull.release, "activate") as switch, patch.object(pull.services, "snapshot"),
              patch.object(pull.services, "intact"), patch.object(pull.seo, "redirects", return_value={}),
              patch.object(pull.seo_manifest, "audit") as audit,
              patch.object(pull, "await_production_check", side_effect=KitError("CI rejette"))):
            previous = Path(folder) / ("0" * 40)
            previous.mkdir()
            target = Path(folder) / self.commit
            with self.assertRaisesRegex(KitError, "CI rejette"):
                pull.promote(target, previous, {})
            self.assertEqual(audit.call_count, 2)
            self.assertEqual([call.args for call in switch.call_args_list], [(target,), (previous,)])
            self.assertFalse(pull.PENDING.exists())

    def test_production_confirmation_is_bound_to_commit_and_main_workflow(self):
        run = {"head_sha": self.commit, "path": ".github/workflows/deploy.yml",
               "event": "push", "head_branch": "main", "status": "completed", "conclusion": "success"}
        for change in ({}, {"conclusion": "failure"}, {"head_sha": "f" * 40}, {"event": "pull_request"}):
            data = json.dumps({"workflow_runs": [run | change]})
            with self.subTest(change=change), patch.object(pull, "command", return_value=subprocess.CompletedProcess([], 0, data)):
                if change:
                    with self.assertRaises(KitError):
                        pull.await_production_check(self.commit, timeout=0)
                else:
                    pull.await_production_check(self.commit, timeout=0)
