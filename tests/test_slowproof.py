import csv
import json
import math
import random
import re

import pytest

from slowproof import cli, judge, page, table


def steady(n, level, spread, seed, reps=1):
    rnd = random.Random(seed)
    return [[rnd.gauss(level, spread) for _ in range(reps)] for _ in range(n)]


def save(path, tests, head=("benchmark", "run", "value", "family")):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(head)
        for i in range(max(len(r) for _, _, r in tests)):
            for name, family, runs in tests:
                if i < len(runs):
                    for v in runs[i]:
                        w.writerow([name, f"r{i}", v, family])
    return str(path)


def run(capsys, *args):
    code = cli.main(list(args))
    return code, capsys.readouterr()


# 1. Finds steps and where they start
def test_finds_one_step_at_the_right_run():
    assert judge.find(steady(40, 100, 1, 1) + steady(30, 110, 1, 2)) == [(40, 1)]


def test_steady_noise_and_one_wild_run_raise_nothing():
    runs = steady(80, 100, 3, 3)
    runs[40] = [400.0]
    assert judge.find(runs) == []


def test_two_steps_and_their_directions():
    got = judge.find(steady(30, 100, 1, 1) + steady(30, 120, 1, 2) + steady(30, 100, 1, 3))
    assert [w for _, w in got] == [1, -1] and [abs(a - b) <= 1 for (a, _), b in zip(got, (30, 60))] == [True, True]


def test_late_alert_is_moved_back_to_the_true_start():
    runs = steady(40, 100, 1, 1) + steady(30, 110, 1, 2)
    step = judge.measure(runs, 46, 1)
    assert step.at == 40 and step.clues["moved"] == pytest.approx(math.log(7))


def test_too_few_runs_give_no_step():
    assert judge.find(steady(5, 100, 1, 1) + steady(5, 200, 1, 2)) == []


def test_flat_lines_do_not_divide_by_zero():
    assert judge.find([[0.0]] * 40) == []
    runs = [[5.0]] * 20 + [[6.0]] * 20
    assert judge.find(runs) == [(20, 1)]
    assert 0 < judge.judge(runs, 20, 1).chance < 1


# 2. The chance follows the clues
def test_each_clue_pushes_the_right_way():
    runs = steady(40, 100, 2, 1) + steady(30, 110, 2, 2)
    base = judge.judge(runs, 40, 1).chance
    assert judge.judge(runs, 40, 1, family=8, others=8).chance > base
    assert judge.judge(runs, 40, 1, real=9).chance > base
    assert judge.judge(runs, 40, 1, noise=9).chance < base
    assert judge.judge(steady(40, 100, 2, 1) + steady(30, 101, 2, 2), 40, 1).chance < base


def test_chance_is_the_same_when_the_unit_changes():
    runs = steady(40, 100, 2, 1) + steady(30, 110, 2, 2)
    small = [[v / 1000 for v in r] for r in runs]
    assert judge.judge(small, 40, 1).chance == pytest.approx(judge.judge(runs, 40, 1).chance, abs=1e-4)


def test_verdict_edges():
    say = lambda c: judge.Step(0, 0, 1, 1, {}, c).verdict
    assert [say(c) for c in (.75, .7499, .5, .4999)] == ["likely real", "unclear", "unclear", "likely noise"]


# 3. The command
def test_tests_that_move_together_help_each_other(tmp_path, capsys):
    move = lambda s: steady(40, 100, 2, s) + steady(30, 112, 2, s + 50)
    alone = save(tmp_path / "a.csv", [("a", "f", move(1)), ("b", "f", steady(70, 100, 2, 9)), ("c", "f", steady(70, 100, 2, 8))])
    group = save(tmp_path / "b.csv", [("a", "f", move(1)), ("b", "f", move(2)), ("c", "f", move(3))])
    one = json.loads(run(capsys, "check", alone, "--json")[1].out)
    many = json.loads(run(capsys, "check", group, "--json")[1].out)
    assert len(one) == 1 and len(many) == 3
    assert next(x for x in many if x["benchmark"] == "a")["chance_real"] > one[0]["chance_real"]


def test_direction_flags(tmp_path, capsys):
    f = save(tmp_path / "t.csv", [("score", "s", steady(40, 100, 1, 1) + steady(30, 80, 1, 2))])
    assert json.loads(run(capsys, "check", f, "--json")[1].out) == []
    assert json.loads(run(capsys, "check", f, "--json", "--both")[1].out)[0]["slower"] is False
    assert json.loads(run(capsys, "check", f, "--json", "--higher-is-better")[1].out)[0]["slower"] is True


def test_record_changes_the_answer(tmp_path, capsys):
    f = save(tmp_path / "t.csv", [("a", "fam", steady(40, 100, 2, 1) + steady(30, 110, 2, 2))])
    rec = tmp_path / "r.csv"
    rec.write_text("family,verdict\n" + "fam,noise\n" * 12)
    plain = json.loads(run(capsys, "check", f, "--json")[1].out)[0]
    known = json.loads(run(capsys, "check", f, "--json", "--record", str(rec))[1].out)[0]
    assert known["chance_real"] < plain["chance_real"] and known["verdict"] == "likely noise"
    assert any("often noise" in w for w in known["why"])


@pytest.mark.parametrize("text, words", [("a,b\n1,2\n", "missing column"), ("benchmark,run,value\nx,1,fast\n", "line 2"),
                                         ("benchmark,run,value\nx,1,nan\n", "line 2"), ("benchmark,run,value\n", "no timings"), ("", "missing column")])
def test_bad_files_get_a_plain_message(tmp_path, capsys, text, words):
    f = tmp_path / "t.csv"
    f.write_text(text)
    code, out = run(capsys, "check", str(f))
    assert code == 2 and words in out.err


def test_missing_file_and_bad_record(tmp_path, capsys):
    assert run(capsys, "check", str(tmp_path / "none.csv"))[0] == 2
    f = save(tmp_path / "t.csv", [("a", "f", steady(20, 1, .1, 1))])
    (tmp_path / "r.csv").write_text("family,verdict\nf,maybe\n")
    code, out = run(capsys, "check", f, "--record", str(tmp_path / "r.csv"))
    assert code == 2 and "real or noise" in out.err


# 4. The demo
def test_demo_page_stands_alone(tmp_path, capsys):
    out = tmp_path / "p" / "index.html"
    code, said = run(capsys, "demo", "--out", str(out))
    text = out.read_text()
    assert code == 0 and said.out.count("Mozilla said") == 12
    assert not re.search(r"https?://|<link|<img|src=", text) and text.count("<article") == 12


def test_page_escapes_names():
    s = {**cli.sample()[0][0], "family": "<script>x</script>"}
    assert "<script>x" not in page.build([(s, cli.sample()[0][1])])


def test_shipped_sample_holds_no_staff_columns():
    text = (page.pathlib.Path(page.__file__).with_name("sample.json")).read_text()
    assert "@" not in text and set().union(*json.loads(text)) == {"family", "way", "real", "t", "family_count", "others_count", "record", "at", "runs"}
