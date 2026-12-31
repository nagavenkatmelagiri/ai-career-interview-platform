"""Practice tests with multiple-choice questions."""
import json
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from apps.practice.models import PracticeArea, PracticeQuestion, PracticeTest
from apps.practice.services import QUESTIONS_PATH
from core.deletion import erase_account
from tests.test_security import client_for

TESTS, QUESTIONS = "/api/v1/practice-tests/", "/api/v1/admin/questions/"
NEW = {
    "area": "DATABASE", "topic": "Keys", "text": "Which one is right?", "options": ["One", "Two", "Three", "Four"],
    "correct": 2, "explanation": "Three is right."}
database = pytest.mark.django_db


def load():
    out = StringIO()
    call_command("load_questions", stdout=out)
    return out.getvalue().strip()


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(username="asha@example.com")


@pytest.fixture
def client(user):
    return client_for(user)


@pytest.fixture
def boss(db):
    return client_for(get_user_model().objects.create_superuser(username="admin@example.com"))


@pytest.fixture
def questions(db):
    load()


def start(client, area="DATABASE", status=201):
    response = client.post(TESTS, {"area": area}, format="json")
    assert response.status_code == status, response.content
    return response.json()


def submit(client, test, answers):
    return client.post(f"{TESTS}{test['id']}/submit/", {"answers": answers}, format="json")


def solutions(test):
    return [question["correct"] for question in PracticeTest.objects.get(pk=test["id"]).questions]


# --- The starter questions ----------------------------------------------------


def test_the_starter_questions_are_complete():
    items = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    assert [sum(item["area"] == area for item in items) for area in PracticeArea.values] == [40, 40]
    assert len({item["code"] for item in items}) == len({item["text"] for item in items}) == 80
    for item in items:
        assert len(set(item["options"])) == 4 and item["options"].count(item["answer"]) == 1, item["code"]
        assert item["topic"] and item["explanation"], item["code"]


@database
def test_the_starter_questions_pass_the_rules_for_administrators(boss, questions):
    for question in PracticeQuestion.objects.all():
        values = {name: getattr(question, name) for name in NEW}
        assert boss.patch(f"{QUESTIONS}{question.pk}/", values, format="json").status_code == 200, question.code


@database
def test_loading_again_adds_only_what_is_missing_and_keeps_edits():
    assert load() == "80 questions added."
    edited, missing = PracticeQuestion.objects.order_by("code")[:2]
    PracticeQuestion.objects.filter(pk=edited.pk).update(text="Edited", is_active=False)
    missing.delete()
    assert load() == "1 questions added."
    edited.refresh_from_db()
    assert (edited.text, edited.is_active, PracticeQuestion.objects.count()) == ("Edited", False, 80)


# --- Taking a test ------------------------------------------------------------


@database
@pytest.mark.parametrize("area", PracticeArea.values)
def test_a_test_has_ten_different_questions_of_its_area(client, questions, area):
    test = start(client, area)
    texts = {question["text"] for question in test["questions"]}
    assert (test["area"], test["question_count"], test["score"], len(texts)) == (area, 10, None, 10)
    assert PracticeQuestion.objects.filter(area=area, text__in=texts).count() == 10
    assert [question["number"] for question in test["questions"]] == list(range(1, 11))


@database
def test_the_shuffled_options_still_point_to_the_right_answer(client, questions):
    test = PracticeTest.objects.get(pk=start(client)["id"])
    for copy in test.questions:
        original = PracticeQuestion.objects.get(text=copy["text"])
        assert copy["options"][copy["correct"]] == original.options[original.correct]
        assert sorted(copy["options"]) == sorted(original.options)


@database
def test_solutions_stay_on_the_server_until_the_test_is_submitted(client, questions):
    test = start(client)
    for body in (test, client.get(f"{TESTS}{test['id']}/").json()):
        for question in body["questions"]:
            assert question["correct"] is question["explanation"] is question["chosen"] is None
    assert "questions" not in client.get(TESTS).json()["results"][0]
    done = submit(client, test, [None] * 10).json()
    assert all(question["explanation"] and question["correct"] is not None for question in done["questions"])


@database
def test_answers_are_marked_and_empty_ones_are_wrong(client, questions):
    test = start(client)
    right = solutions(test)
    answers = [*right[:6], *[(answer + 1) % 4 for answer in right[6:9]], None]
    response = submit(client, test, answers)
    assert (response.status_code, response.json()["score"]) == (200, 6)
    saved = client.get(f"{TESTS}{test['id']}/").json()
    assert [question["chosen"] for question in saved["questions"]] == answers
    assert [question["correct"] for question in saved["questions"]] == right
    assert saved["submitted_at"]


@database
def test_a_test_can_be_submitted_only_once(client, questions):
    test = start(client)
    submit(client, test, [None] * 10)
    again = submit(client, test, solutions(test))
    assert (again.status_code, again.json()["code"]) == (409, "already_submitted")
    assert client.get(f"{TESTS}{test['id']}/").json()["score"] == 0


@database
@pytest.mark.parametrize("answers", [[], [0] * 9, [0] * 11, [4] + [0] * 9, [-1] + [0] * 9, ["x"] + [0] * 9, None, "0"])
def test_wrong_answer_lists_are_refused(client, questions, answers):
    test = start(client)
    assert submit(client, test, answers).status_code == 400
    assert PracticeTest.objects.get().submitted_at is None


@database
def test_an_unfinished_test_is_continued_and_a_finished_one_is_not(client, questions):
    first = start(client)
    assert start(client, status=200)["id"] == first["id"]
    other = start(client, "APTITUDE")
    submit(client, first, [None] * 10)
    third = start(client)
    submit(client, other, [None] * 10)
    assert [test["id"] for test in client.get(TESTS).json()["results"]] == [third["id"], other["id"], first["id"]]


@database
def test_the_database_allows_one_unfinished_test_per_area(user):
    PracticeTest.objects.create(user=user, area="DATABASE", questions=[])
    with pytest.raises(IntegrityError), transaction.atomic():
        PracticeTest.objects.create(user=user, area="DATABASE", questions=[])


@database
def test_a_test_needs_a_known_area_enough_questions_and_a_login(client, questions):
    assert client.post(TESTS, {"area": "COOKING"}, format="json").status_code == 400
    PracticeQuestion.objects.filter(pk__in=PracticeQuestion.objects.filter(area="DATABASE")[:31]).update(is_active=False)
    assert start(client, status=409)["code"] == "not_enough_questions"
    assert APIClient().get(TESTS).status_code == APIClient().post(TESTS, {"area": "DATABASE"}).status_code == 401


@database
def test_switched_off_questions_are_not_asked(client, questions):
    kept = list(PracticeQuestion.objects.filter(area="DATABASE")[:10])
    PracticeQuestion.objects.filter(area="DATABASE").exclude(pk__in=[q.pk for q in kept]).update(is_active=False)
    assert {question["text"] for question in start(client)["questions"]} == {question.text for question in kept}


@database
def test_editing_a_question_does_not_change_a_started_test(client, questions):
    test = start(client)
    PracticeQuestion.objects.update(text="Edited", options=["a", "b", "c", "d"], correct=0)
    assert client.get(f"{TESTS}{test['id']}/").json()["questions"] == test["questions"]
    assert submit(client, test, solutions(test)).json()["score"] == 10


@database
def test_deleting_an_account_erases_its_tests_but_no_questions(client, user, questions):
    start(client)
    erase_account(user)
    assert (PracticeTest.objects.count(), PracticeQuestion.objects.count()) == (0, 80)


# --- Administrators -----------------------------------------------------------


@database
def test_only_administrators_reach_the_questions(client):
    question = PracticeQuestion.objects.create(**NEW)
    for person, status in ((client, 403), (APIClient(), 401)):
        for method, path in (("get", QUESTIONS), ("post", QUESTIONS), ("get", f"{QUESTIONS}{question.pk}/"),
                             ("patch", f"{QUESTIONS}{question.pk}/")):
            body = {} if method == "get" else {"data": NEW, "format": "json"}
            assert getattr(person, method)(path, **body).status_code == status, (method, path)
    assert PracticeQuestion.objects.count() == 1


@database
def test_an_administrator_adds_changes_and_switches_off_a_question(boss):
    created = boss.post(QUESTIONS, {**NEW, "code": "mine"}, format="json")
    assert created.status_code == 201
    question = created.json()
    assert {name: question[name] for name in NEW} == NEW and question["is_active"] is True
    assert PracticeQuestion.objects.get().code is None
    path = f"{QUESTIONS}{question['id']}/"
    assert boss.patch(path, {"is_active": False}, format="json").json() == {**question, "is_active": False}
    assert boss.patch(path, {"text": "Changed?"}, format="json").json()["text"] == "Changed?"
    assert (boss.put(path, NEW, format="json").status_code, boss.delete(path).status_code) == (405, 405)


@database
def test_questions_are_listed_newest_first_and_by_area(boss):
    for area in ("DATABASE", "APTITUDE", "DATABASE"):
        PracticeQuestion.objects.create(**{**NEW, "area": area})
    listed = boss.get(QUESTIONS).json()["results"]
    assert [question["area"] for question in listed] == ["DATABASE", "APTITUDE", "DATABASE"]
    assert listed[0]["created_at"] > listed[2]["created_at"]
    assert boss.get(QUESTIONS, {"area": "APTITUDE"}).json()["count"] == 1


@database
@pytest.mark.parametrize("change", [
    {"area": "COOKING"}, {"topic": " "}, {"topic": "x" * 61}, {"text": ""}, {"text": "a\x00b"}, {"explanation": ""},
    {"options": ["a", "b", "c"]}, {"options": ["a", "b", "c", "d", "e"]}, {"options": ["a", "b", "c", " "]},
    {"options": ["a", "b", "c", "a "]}, {"correct": 4}, {"correct": -1}, {"correct": None}])
def test_wrong_questions_are_refused(boss, change):
    response = boss.post(QUESTIONS, {**NEW, **change}, format="json")
    assert response.status_code == 400 and set(response.json()) == set(change)
    assert not PracticeQuestion.objects.exists()
