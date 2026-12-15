from pathlib import Path

import pytest

from tt_referee.labels import Event, load_video, net_x, winner_from_ending

FIX = Path(__file__).parent / "fixtures"


@pytest.mark.parametrize("label,winner", [
    ("left_out", "right"),
    ("right_winner", "right"),
    ("left_double_bounce", "left"),
    ("right_not_hitting_ball", "left"),
    ("left_net", "right"),
    ("right_miss_on_own_side", "left"),
])
def test_winner_from_ending(label, winner):
    assert winner_from_ending(label) == winner


def test_winner_from_ending_rejects_unknown():
    with pytest.raises(ValueError):
        winner_from_ending("left_banana")


def test_net_x_is_table_centre_in_full_res_pixels():
    # table pixels x 100..219 in a 320-wide mask -> centre 160 -> *6 = 960
    assert net_x("fx", FIX) == pytest.approx(960)


def test_two_rallies_cut_at_serves_and_endings():
    r1, r2 = load_video("fx", FIX)
    assert (r1.video, r1.start, r1.end, r1.server) == ("fx", 100, 200, "right")
    assert (r1.ending, r1.truth_winner) == ("out", "right")
    assert (r2.start, r2.end, r2.server) == (300, 380, "left")
    assert (r2.ending, r2.truth_winner) == ("not_hitting_ball", "left")


def test_rally_events_merge_markup_and_strokes_sorted():
    r1 = load_video("fx", FIX)[0]
    assert [(e.frame, e.kind) for e in r1.events] == [
        (100, "serve"), (110, "bounce"), (130, "bounce"), (140, "net"), (150, "hit")]
    assert r1.events[0].side == "right" and r1.events[4].side == "left"


def test_bounce_side_from_ball_x_vs_net_x():
    r1 = load_video("fx", FIX)[0]
    assert r1.events[1] == Event(110, "bounce", "left")  # x 900 < 960
    assert r1.events[3].side == "left"  # net event x 958


def test_absent_ball_uses_nearest_labelled_frame_within_4():
    # frame 130 has x=-1, frame 133 has x=1000 -> right (Review Focus 1)
    assert load_video("fx", FIX)[0].events[2].side == "right"


def test_absent_ball_beyond_4_frames_gives_unknown_side():
    r2 = load_video("fx", FIX)[1]
    bounce = [e for e in r2.events if e.kind == "bounce"]
    assert bounce == [Event(310, "bounce", None)]


def test_endings_without_serve_still_make_rallies_with_server_none():
    r1, r2 = load_video("noserve", FIX)
    assert (r1.start, r1.end, r1.server, r1.truth_winner) == (150, 200, None, "right")
    assert (r2.start, r2.end, r2.server, r2.truth_winner) == (250, 380, None, "right")
    assert [(e.frame, e.kind, e.side) for e in r2.events] == [(250, "hit", "right"), (260, "bounce", "right")]


def test_duplicate_ending_one_frame_later_is_dropped():
    # real case: game_2 has right_winner at 76387 and again at 76388; fixture has 380 and 381
    rallies = load_video("noserve", FIX)
    assert [(r.start, r.end) for r in rallies] == [(150, 200), (250, 380)]


def test_duplicate_ending_window_includes_two_frames_but_not_three(monkeypatch):
    events = [Event(f, "ending", "right", "winner") for f in (100, 102, 103)]
    monkeypatch.setattr("tt_referee.labels._events", lambda name, root: events)
    assert [r.end for r in load_video("synthetic", FIX)] == [100, 103]
