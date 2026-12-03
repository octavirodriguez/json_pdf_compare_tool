from pathlib import Path

import qa_sample
import qa_slack

SLACK_MESSAGE = {
    "ts": "1764671520.000100",
    "text": "*SEG_SOCIAL_CERT_INTEGRAL_PRESTACIONES* has been randomly picked for QA.",
    "blocks": [{"type": "section", "text": {"type": "mrkdwn", "text": (
        "*SEG_SOCIAL_CERT_INTEGRAL_PRESTACIONES* has been randomly picked for QA.\n"
        "BotsId: `8e81973e-0bec-47b0-b898-d190f9ebdacc`\n"
        "SessionId: `6b4cb242-4a23-4596-a217-beaddbc496cb`\n"
        "File #1: `92276658-1e27-41c0-8a6a-63ec24ede6a4` (`application/pdf`)\n"
        "File #2: `ae97ba94-d0ed-482f-8f6d-05584ef8aa38` (`application/json`)"
    )}}],
    "reactions": [{"name": "eyes", "count": 1}],
}


def test_slack_markdown_message_is_parsed():
    sample = qa_sample.parse_messages(qa_slack.message_text(SLACK_MESSAGE))[0]
    assert sample.doc_type == "SEG_SOCIAL_CERT_INTEGRAL_PRESTACIONES"
    assert [f.mime for f in sample.files] == ["application/pdf", "application/json"]


def test_already_ok_detects_check_reaction():
    assert not qa_slack.already_ok(SLACK_MESSAGE)
    assert qa_slack.already_ok({"reactions": [{"name": "white_check_mark"}]})


class FakeSlack:
    def __init__(self):
        self.reactions, self.dms = [], []

    def add_ok_reaction(self, channel, ts):
        self.reactions.append(ts)

    def permalink(self, channel, ts):
        return f"https://slack/{ts}"

    def own_user_id(self):
        return "U1"

    def dm(self, user, text):
        self.dms.append(text)


def test_only_fully_ok_samples_get_reaction_and_dm_has_no_values():
    ok = qa_sample.Sample("OK_DOC", slack_ts="1", results=[{"matches": [("a", "SECRET")], "mismatches": [], "unverifiable": []}])
    review = qa_sample.Sample("REVIEW_DOC", slack_ts="2", results=[{"matches": [], "mismatches": [], "unverifiable": [("b", "SECRET")]}])
    empty = qa_sample.Sample("BDE_CIRBE", slack_ts="3")
    slack = FakeSlack()
    qa_sample.notify_slack(slack, "C1", [ok, review, empty], Path("audit_report_x.md"))
    assert slack.reactions == ["1"]
    assert "SECRET" not in slack.dms[0]
    assert "REVIEW_DOC" in slack.dms[0] and "BDE_CIRBE" in slack.dms[0]
