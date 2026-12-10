#!/usr/bin/env python3
"""Tests pour audit_actions.py — find_uses() et classify() (resolve_ref_sha mocké)."""
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(__file__))

import audit_actions
from audit_actions import find_uses, classify, SHA_RE

WORKFLOW_YAML = """
name: CI
on: push
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Setup Python
        uses: actions/setup-python@v5
      - name: Local action
        uses: ./.github/actions/my-action
  deploy:
    uses: owner/repo/.github/workflows/reusable.yml@main
"""

# SHA factice pour éviter tout appel réseau
FAKE_SHA = "b" * 40


class TestFindUses(unittest.TestCase):
    def test_extracts_all_uses(self):
        result = find_uses(WORKFLOW_YAML)
        uses = [u for _, u in result]
        self.assertIn("actions/checkout@v4", uses)
        self.assertIn("actions/setup-python@v5", uses)
        self.assertIn("./.github/actions/my-action", uses)
        self.assertIn("owner/repo/.github/workflows/reusable.yml@main", uses)

    def test_count(self):
        self.assertEqual(len(find_uses(WORKFLOW_YAML)), 4)

    def test_invalid_yaml(self):
        self.assertEqual(find_uses("{{{ pas du yaml"), [])

    def test_no_jobs(self):
        self.assertEqual(find_uses("name: vide\non: push"), [])


class TestClassify(unittest.TestCase):
    def test_sha_pinned_ok(self):
        with patch.object(audit_actions, "resolve_ref_sha", return_value=FAKE_SHA):
            status, owner_repo, ref, sha = classify(f"actions/stale@{FAKE_SHA}")
        self.assertEqual(status, "ok")
        self.assertEqual(sha, FAKE_SHA)

    def test_tag_unpinned(self):
        with patch.object(audit_actions, "resolve_ref_sha", return_value=FAKE_SHA):
            status, owner_repo, ref, sha = classify("actions/checkout@v4")
        self.assertEqual(status, "unpinned")
        self.assertEqual(owner_repo, "actions/checkout")
        self.assertEqual(ref, "v4")
        self.assertEqual(sha, FAKE_SHA)

    def test_docker(self):
        status, *_ = classify("docker://alpine:3.19")
        self.assertEqual(status, "docker")

    def test_local_action(self):
        status, *_ = classify("./.github/actions/my-action")
        self.assertEqual(status, "local")

    def test_no_ref_defaults_head(self):
        with patch.object(audit_actions, "resolve_ref_sha", return_value=FAKE_SHA):
            status, owner_repo, ref, sha = classify("actions/checkout")
        self.assertEqual(status, "unpinned")
        self.assertEqual(ref, "HEAD")


class TestShaRegex(unittest.TestCase):
    def test_valid_sha(self):
        self.assertTrue(SHA_RE.match("a" * 40))

    def test_tag_not_sha(self):
        self.assertFalse(SHA_RE.match("v4"))

    def test_too_short(self):
        self.assertFalse(SHA_RE.match("a" * 39))


if __name__ == "__main__":
    unittest.main()
