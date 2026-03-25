"""Validate configuration files and project structure."""

import json
import os
import pytest
import yaml

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_yaml(path):
    with open(os.path.join(PROJECT_ROOT, path), "r") as f:
        return yaml.safe_load(f)


def load_json(path):
    with open(os.path.join(PROJECT_ROOT, path), "r") as f:
        return json.load(f)


class TestDockerCompose:
    def test_parses(self):
        config = load_yaml("docker-compose.yml")
        assert "services" in config

    def test_required_services(self):
        config = load_yaml("docker-compose.yml")
        for svc in ["aiops-app", "prometheus", "alertmanager"]:
            assert svc in config["services"]


class TestPrometheusConfig:
    def test_prometheus_yml_parses(self):
        config = load_yaml("prometheus/prometheus.yml")
        assert "scrape_configs" in config

    def test_alertmanager_yml_parses(self):
        config = load_yaml("prometheus/alertmanager.yml")
        assert "receivers" in config

    def test_alerts_yml_parses(self):
        config = load_yaml("prometheus/alerts.yml")
        assert "groups" in config


class TestMockAlerts:
    @pytest.mark.parametrize("alert_file", [
        "mock_alerts/sample_alerts.json",
        "mock_alerts/crashloop_alert.json",
        "mock_alerts/db_connection_alert.json",
    ])
    def test_alert_valid_json(self, alert_file):
        data = load_json(alert_file)
        assert "alerts" in data
        assert len(data["alerts"]) > 0
        alert = data["alerts"][0]
        assert "labels" in alert
        assert "alertname" in alert["labels"]
        assert "annotations" in alert


class TestRunbooks:
    def test_runbooks_exist(self):
        runbooks_dir = os.path.join(PROJECT_ROOT, "runbooks")
        files = [f for f in os.listdir(runbooks_dir) if f.endswith(".md")]
        assert len(files) >= 3

    def test_runbooks_have_content(self):
        runbooks_dir = os.path.join(PROJECT_ROOT, "runbooks")
        for f in os.listdir(runbooks_dir):
            if f.endswith(".md"):
                path = os.path.join(runbooks_dir, f)
                content = open(path).read()
                assert len(content) > 100, f"Runbook too short: {f}"
                assert "##" in content, f"Runbook missing sections: {f}"


class TestProjectStructure:
    def test_source_modules_have_init(self):
        for module in ["rag_pipeline", "incident_processor", "notification", "postmortem", "storage"]:
            init_path = os.path.join(PROJECT_ROOT, "src", module, "__init__.py")
            assert os.path.exists(init_path), f"Missing __init__.py in {module}"

    def test_requirements_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "requirements.txt"))

    def test_dockerfile_exists(self):
        assert os.path.exists(os.path.join(PROJECT_ROOT, "Dockerfile"))


class TestNoHardcodedSecrets:
    def test_no_api_keys_in_source(self):
        secret_patterns = ["sk-", "sk_live_", "AKIA", "xoxb-"]
        src_dir = os.path.join(PROJECT_ROOT, "src")
        for root, dirs, files in os.walk(src_dir):
            for f in files:
                if f.endswith(".py"):
                    content = open(os.path.join(root, f)).read()
                    for pattern in secret_patterns:
                        assert pattern not in content, f"Secret pattern {pattern} in {f}"

    def test_env_example_has_no_real_keys(self):
        content = open(os.path.join(PROJECT_ROOT, ".env.example")).read()
        # Skip commented-out placeholder lines
        active_lines = [l for l in content.splitlines() if not l.strip().startswith("#")]
        active_content = "\n".join(active_lines)
        assert "sk-" not in active_content
        assert "xoxb-" not in active_content
