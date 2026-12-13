"""similarity.py with a fake model (no call to a provider)."""
import json

import similarity as S


class FakeModel:
    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.seen = reply, error, []

    def invoke(self, messages):
        self.seen.append(messages)
        if self.error:
            raise self.error
        return type("Reply", (), {"content": self.reply})()


PROJECTS = [{"Client": "A central ministry", "Description": "security guards, 40 posts", "Value (rupees)": "1"},
            {"Client": "A port trust", "Description": "IT help desk", "Value (rupees)": "2"},
            {"Client": "A hospital", "Description": "services", "Value (rupees)": "3"}]


def test_each_project_gets_the_models_judgement_and_only_its_description_is_sent():
    reply = json.dumps({"projects": [{"n": 1, "judgement": "similar", "reason": "security guards"},
                                     {"n": 2, "judgement": "Not similar", "reason": "IT, not security"},
                                     {"n": 3, "judgement": "unclear", "reason": "too vague"}]})
    m = FakeModel("Here: " + reply)
    got = S.judge("Security Manpower Service - Unarmed Security Guard", PROJECTS, m)
    assert got == {0: ("similar", "security guards"), 1: ("not similar", "IT, not security"),
                   2: ("unclear", "too vague"), "tender_roles": []}
    sent = m.seen[0][1].content
    assert "1. security guards, 40 posts" in sent and "A central ministry" not in sent


def test_a_missing_or_odd_answer_is_unclear():
    reply = json.dumps({"projects": [{"n": 1, "judgement": "probably"}, {"n": 7, "judgement": "similar"}]})
    got = S.judge("Housekeeping", PROJECTS, FakeModel(reply))
    assert [got[i][0] for i in range(3)] == ["unclear"] * 3
    assert S.judge("Housekeeping", PROJECTS, FakeModel("not JSON"))[0][0] == "unclear"
    down = S.judge("Housekeeping", PROJECTS, FakeModel(error=TimeoutError()))
    assert down[0] == ("unclear", "the model could not be reached (TimeoutError)")
    assert S.judge("Housekeeping", [], FakeModel("{}")) == {}


def test_the_rubric_asks_for_unclear_when_in_doubt():
    assert 'When in doubt between "similar" and "not similar", answer "unclear"' in S.SYSTEM
    assert "sweepers, cleaners or housekeeping staff for unskilled manpower" in S.SYSTEM


def test_the_same_description_is_judged_once_and_the_roles_are_kept():
    projects = [{"Description": "housekeeping, 12 posts"}, {"Description": "security guards"},
                {"Description": "housekeeping, 12 posts"}]
    reply = json.dumps({"tender_roles": ["multi-tasking staff", "para-legal staff"],
                        "projects": [{"n": 1, "judgement": "unclear", "reason": "MTS may include cleaning"},
                                     {"n": 2, "judgement": "not similar", "reason": "security"}]})
    m = FakeModel(reply)
    got = S.judge("Facility Management Service - MTS", projects, m)
    assert got[0] == got[2] == ("unclear", "MTS may include cleaning") and got[1][0] == "not similar"
    assert got["tender_roles"] == ["multi-tasking staff", "para-legal staff"]
    assert m.seen[0][1].content.count("housekeeping, 12 posts") == 1
    assert "never against the other projects" in S.SYSTEM


def test_roles_given_as_one_string_are_kept():
    assert S.roles('{"tender_roles": "skilled admin staff", "projects": []}') == ["skilled admin staff"]
    assert S.roles('{"tender_roles": "", "projects": []}') == [] and S.roles("no JSON") == []
