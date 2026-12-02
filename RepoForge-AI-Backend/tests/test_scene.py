import random

from app.visual import scene as S


def test_scene_is_deterministic():
    assert S.make_scene("Animals", "p", 1, "n") == S.make_scene("Animals", "p", 1, "n")


def test_reference_answers_match_themselves_and_pixel_solver(tmp_path):
    hits = total = 0
    for i in range(25):
        sc = S.make_scene("Landscapes", "demo", i)
        path = tmp_path / f"{i}.png"
        S.render_scene(sc, str(path))
        for t in S.TASK_TYPES:
            qa = S.make_qa(sc, t, random.Random(i))
            assert S.answers_match(qa["answer"], qa["answer"], qa["meta"]["kind"])
            got = S.solve_from_pixels(str(path), qa["question"], qa["meta"]["kind"])
            hits += S.answers_match(qa["answer"], got, qa["meta"]["kind"])
            total += 1
    assert hits / total > 0.95


def test_answer_matching_rules():
    assert S.answers_match("3", "There are three", "count")
    assert not S.answers_match("3", "4", "count")
    assert S.answers_match("red", "The color is Red.", "color")
    assert not S.answers_match("red", "blue", "color")
    assert S.answers_match("circle, square", "squares and circles", "set")
    assert not S.answers_match("circle, square", "circle", "set")
    assert not S.answers_match("red", "", "color")
