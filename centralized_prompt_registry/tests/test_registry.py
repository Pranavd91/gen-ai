import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from client import PromptRegistryClient
from fastapi.testclient import TestClient
from registry import create_app

TOKENS = {
    "editor": "test-editor-key-000000",
    "reviewer": "test-reviewer-key-000000",
    "deployer": "test-deployer-key-000000",
    "reader": "test-reader-key-000000",
    "sameauthor": "test-sameauthor-key-000000",
}
PRINCIPALS = {
    token: {
        "actor": "editor" if role == "sameauthor" else role,
        "role": "reviewer" if role == "sameauthor" else role,
    }
    for role, token in TOKENS.items()
}
BODY = {
    "description": "Example",
    "system_template": "Use only supplied evidence.",
    "user_template": "{context}\n{question}",
    "model_settings": {"model_id": "example-model", "temperature": 0.1},
}
EVIDENCE = {
    "evaluation_score": 0.92,
    "evaluation_run_id": "test-run",
    "notes": "Synthetic test data",
}


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "test.db")
        self.http = TestClient(create_app(self.db, PRINCIPALS))
        self.prefix = "/v1/prompts/hr_rag_prompt"

    def tearDown(self):
        self.http.close()
        self.tmp.cleanup()

    def call(self, method, path, role, body=None):
        return self.http.request(
            method,
            self.prefix + path,
            headers={"Authorization": f"Bearer {TOKENS[role]}"},
            json=body,
        )

    def create(self, body=None):
        response = self.call("POST", "/versions", "editor", body or BODY)
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def approve(self, version):
        response = self.call(
            "POST", f"/versions/{version}/approve", "reviewer", EVIDENCE
        )
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def promote(self, version, expected, role="deployer", alias="production"):
        return self.call(
            "PUT",
            f"/aliases/{alias}",
            role,
            {
                "version": version,
                "expected_version": expected,
                "reason": "test",
            },
        )

    def test_lifecycle_release_rollback_and_audit(self):
        v1 = self.create()
        self.assertEqual(v1["status"], "draft")
        self.assertEqual(v1["input_variables"], ["context", "question"])
        self.approve(1)
        self.assertEqual(self.promote(1, None).status_code, 200)
        v2 = self.create({**BODY, "system_template": "Be concise."})
        self.assertEqual(v2["version"], 2)
        self.assertNotEqual(v1["content_hash"], v2["content_hash"])
        self.approve(2)
        self.assertEqual(self.promote(2, 1).status_code, 200)
        self.assertEqual(
            self.call("GET", "/aliases/production", "reader").json()["version"], 2
        )
        self.assertEqual(self.promote(1, 2).status_code, 200)
        resolved = self.call("GET", "/aliases/production", "reader").json()
        self.assertEqual(resolved["version"], 1)
        self.assertEqual(resolved["content_hash"], v1["content_hash"])
        self.assertEqual(self.call("GET", "/versions/2", "reader").json()["version"], 2)
        audit = self.call("GET", "/audit", "deployer").json()
        self.assertEqual(len(audit), 7)
        self.assertEqual(audit[-1]["details"]["old_version"], 2)
        self.assertEqual(audit[-1]["details"]["new_version"], 1)

    def test_authorization_and_draft_visibility(self):
        self.assertEqual(self.http.get(self.prefix + "/versions/1").status_code, 401)
        self.assertEqual(
            self.call("POST", "/versions", "reader", BODY).status_code, 403
        )
        self.create()
        self.assertEqual(self.call("GET", "/versions/1", "reader").status_code, 404)
        self.assertEqual(
            self.call(
                "POST", "/versions/1/approve", "sameauthor", EVIDENCE
            ).status_code,
            403,
        )
        self.assertEqual(
            self.call("POST", "/versions/1/approve", "editor", EVIDENCE).status_code,
            403,
        )
        self.assertEqual(self.promote(1, None).status_code, 409)
        self.assertEqual(self.call("GET", "/audit", "reader").status_code, 403)
        self.approve(1)
        self.assertEqual(self.promote(1, None, role="reader").status_code, 403)
        self.assertEqual(
            self.call("POST", "/versions/1/approve", "reviewer", EVIDENCE).status_code,
            409,
        )

    def test_alias_compare_and_swap(self):
        self.create()
        self.approve(1)
        self.promote(1, None)
        self.create()
        self.approve(2)
        response = self.promote(2, None)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"]["current_version"], 1)
        self.assertEqual(self.promote(2, 1).status_code, 200)
        self.assertEqual(self.promote(1, 1).status_code, 409)
        self.assertEqual(self.promote(1, None, alias="staging").status_code, 200)

    def test_template_validation_and_rendering(self):
        invalid = [
            "{object.__class__}",
            "{question[0]}",
            "{question!r}",
            "{question:>10}",
            "{",
            "{}",
        ]
        for template in invalid:
            with self.subTest(template=template):
                self.assertEqual(
                    self.call(
                        "POST",
                        "/versions",
                        "editor",
                        {**BODY, "user_template": template},
                    ).status_code,
                    422,
                )
        version = self.create(
            {**BODY, "user_template": "{{literal}} {context} {question}"}
        )
        rendered = PromptRegistryClient.render(version, question="What?", context="{x}")
        self.assertEqual(rendered[1]["content"], "{literal} {x} What?")
        with self.assertRaises(ValueError):
            PromptRegistryClient.render(version, question="What?")
        with self.assertRaises(ValueError):
            PromptRegistryClient.render(
                version, question="What?", context="x", extra="y"
            )

    def test_immutable_version_in_database(self):
        self.create()
        with sqlite3.connect(self.db) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("UPDATE prompt_versions SET content='tampered'")
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("DELETE FROM prompt_versions")

    def test_client_against_service(self):
        self.create()
        self.approve(1)
        self.promote(1, None)
        sdk = PromptRegistryClient(
            "http://testserver", TOKENS["reader"], http_client=self.http
        )
        first = sdk.get_prompt("hr_rag_prompt")
        self.assertEqual(first["cache_status"], "registry")
        self.assertEqual(sdk.get_prompt("hr_rag_prompt")["cache_status"], "fresh_cache")
        self.assertEqual(sdk.get_prompt("hr_rag_prompt", version=1)["version"], 1)
        with self.assertRaises(ValueError):
            sdk.get_prompt("hr_rag_prompt", alias="production", version=1)


class CacheTests(unittest.TestCase):
    def test_bounded_fallback_and_auth_failure(self):
        state = {"status": 200}

        def response(request):
            if state["status"] == 200:
                return httpx.Response(
                    200,
                    json={"name": "hr_rag_prompt", "version": 1, "status": "approved"},
                )
            return httpx.Response(state["status"], json={})

        with httpx.Client(transport=httpx.MockTransport(response)) as http:
            sdk = PromptRegistryClient(
                "https://local.example",
                "unused",
                ttl=10,
                max_stale=20,
                http_client=http,
            )
            with patch("client.monotonic", return_value=100):
                self.assertEqual(
                    sdk.get_prompt("hr_rag_prompt")["cache_status"], "registry"
                )
            state["status"] = 503
            with patch("client.monotonic", return_value=115):
                self.assertEqual(
                    sdk.get_prompt("hr_rag_prompt")["cache_status"], "stale_fallback"
                )
            with patch("client.monotonic", return_value=131):
                with self.assertRaises(httpx.HTTPStatusError):
                    sdk.get_prompt("hr_rag_prompt")
            state["status"] = 403
            with patch("client.monotonic", return_value=115):
                with self.assertRaises(httpx.HTTPStatusError):
                    sdk.get_prompt("hr_rag_prompt")
                self.assertFalse(sdk.cache)

    def test_network_failure_without_cache(self):
        def response(request):
            raise httpx.ConnectError("offline", request=request)

        with httpx.Client(transport=httpx.MockTransport(response)) as http:
            sdk = PromptRegistryClient(
                "https://local.example", "unused", http_client=http
            )
            with self.assertRaises(httpx.ConnectError):
                sdk.get_prompt("hr_rag_prompt")


if __name__ == "__main__":
    unittest.main()
