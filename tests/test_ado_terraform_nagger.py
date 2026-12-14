import datetime
import importlib.util
import pathlib
import sys
import tempfile
import unittest
from unittest import mock


SCRIPT_PATH = (
    pathlib.Path(__file__).resolve().parents[1]
    / "scripts"
    / "ado-terraform-nagger.py"
)
SPEC = importlib.util.spec_from_file_location(
    "ado_terraform_nagger",
    SCRIPT_PATH,
)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader

original_argv = sys.argv
try:
    sys.argv = ["ado-terraform-nagger.py", "-f", "nagger-versions.yaml"]
    SPEC.loader.exec_module(MODULE)
finally:
    sys.argv = original_argv


class TerraformMaximumVersionTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "terraform_provider_maximum_versions": {
                "registry.terraform.io/hashicorp/azurerm": {
                    "version": "5.16.0",
                },
            },
            "terraform": {
                "terraform": {
                    "version": "1.3.4",
                    "maximum_version": "1.17.2",
                    "date_deadline": "2024-12-30",
                },
                "registry.terraform.io/hashicorp/azurerm": {
                    "version": "4.0.0",
                    "date_deadline": "2026-03-30",
                },
            },
        }
        self.current_date = datetime.date(2026, 12, 8)

    @mock.patch.object(MODULE, "log_message")
    def test_fails_when_terraform_version_is_above_maximum(self, log_message):
        alert_level, message = MODULE.terraform_version_checker(
            "1.17.3",
            self.config,
            self.current_date,
            "component",
        )

        self.assertEqual(alert_level, "error")
        self.assertIn("above policy maximum v1.17.2", message)
        log_message.assert_called_once_with(
            "error",
            mock.ANY,
        )
        self.assertIn("1.17.3", log_message.call_args.args[1])

    @mock.patch.object(MODULE, "log_message")
    def test_fails_when_provider_version_is_above_maximum(self, log_message):
        alert_level, message, end_support_date = (
            MODULE.terraform_provider_checker(
                "registry.terraform.io/hashicorp/azurerm",
                "5.17.0",
                self.config,
                self.current_date,
                "component",
            )
        )

        self.assertEqual(alert_level, "error")
        self.assertEqual(end_support_date, "")
        self.assertIn("above policy maximum 5.16.0", message)
        log_message.assert_called_once_with(
            "error",
            mock.ANY,
        )
        self.assertIn("5.17.0", log_message.call_args.args[1])

    @mock.patch.object(MODULE, "log_message")
    def test_fails_when_hashicorp_provider_is_not_in_maximum_list(
        self,
        log_message,
    ):
        alert_level, message, end_support_date = (
            MODULE.terraform_provider_checker(
                "registry.terraform.io/hashicorp/dummy",
                "1.0.0",
                self.config,
                self.current_date,
                "component",
            )
        )

        self.assertEqual(alert_level, "error")
        self.assertEqual(end_support_date, "")
        self.assertIn("not listed in terraform_provider_maximum_versions", message)
        log_message.assert_called_once_with(
            "error",
            mock.ANY,
        )
        self.assertIn("hashicorp/dummy", log_message.call_args.args[1])


class TerraformModuleBranchTests(unittest.TestCase):
    BRANCH = "DTSPO-31965/remove-jenkins-ptl-access"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config = {
            "terraform_modules": {
                "cnp-module-key-vault": {
                    "pattern": self.BRANCH,
                    "version": "master",
                    "date_deadline": "2026-12-01",
                },
            },
        }

    def write(self, relative_path, content):
        path = pathlib.Path(self.tmp.name) / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def check(self, current_date):
        return MODULE.terraform_module_branch_checker(
            self.tmp.name,
            self.config,
            current_date,
        )

    @mock.patch.object(MODULE, "log_message")
    def test_errors_after_deadline_for_pinned_branch(self, log_message):
        self.write(
            "components/kv/vault.tf",
            f'source = "git@github.com:hmcts/cnp-module-key-vault?ref={self.BRANCH}"\n',
        )

        alerts = self.check(datetime.date(2026, 12, 14))

        self.assertEqual([level for level, _ in alerts], ["error"])
        self.assertIn("components/kv/vault.tf", alerts[0][1])
        log_message.assert_called_once_with("error", mock.ANY)

    @mock.patch.object(MODULE, "log_message")
    def test_warns_up_to_deadline(self, log_message):
        self.write(
            "main.tf",
            f'source = "github.com/hmcts/cnp-module-key-vault.git?ref={self.BRANCH}"\n',
        )

        alerts = self.check(datetime.date(2026, 12, 1))

        self.assertEqual([level for level, _ in alerts], ["warning"])
        log_message.assert_called_once_with("warning", mock.ANY)

    @mock.patch.object(MODULE, "log_message")
    def test_ignores_master_other_branches_and_downloaded_modules(self, log_message):
        self.write("main.tf", 'source = "git@github.com:hmcts/cnp-module-key-vault?ref=master"\n')
        self.write(
            "other.tf",
            f'source = "git@github.com:hmcts/cnp-module-key-vault?ref={self.BRANCH}-2"\n',
        )
        self.write(
            ".terraform/modules/kv/main.tf",
            f'source = "git@github.com:hmcts/cnp-module-key-vault?ref={self.BRANCH}"\n',
        )

        self.assertEqual(self.check(datetime.date(2026, 12, 14)), [])
        log_message.assert_not_called()

    @mock.patch.object(MODULE, "log_message")
    def test_supports_multiple_patterns(self, log_message):
        self.config["terraform_modules"]["cnp-module-key-vault"]["pattern"] = (
            f"{self.BRANCH}-2 | other-branch"
        )
        self.write(
            "main.tf",
            f'source = "git@github.com:hmcts/cnp-module-key-vault?ref={self.BRANCH}-2"\n',
        )

        alerts = self.check(datetime.date(2026, 12, 14))

        self.assertEqual([level for level, _ in alerts], ["error"])


if __name__ == "__main__":
    unittest.main()
