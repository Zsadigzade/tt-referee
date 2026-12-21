from tt_referee.judge import _infer_hits, rally_winner
from tt_referee.labels import Event


def ev(*items):
    """ev(("hit", "right"), ("bounce", "left")) -> events at frames 10, 20, ..."""
    return [Event(10 * (i + 1), kind, side) for i, (kind, side) in enumerate(items)]


def test_winner_last_hitter_lands_on_opponent_side():
    assert rally_winner(ev(("hit", "right"), ("bounce", "left"))) == "right"


def test_own_side_bounce_is_a_fault():
    assert rally_winner(ev(("hit", "left"), ("bounce", "left"))) == "right"


def test_out_no_bounce_after_last_hit():
    assert rally_winner(ev(("bounce", "right"), ("hit", "left"))) == "right"


def test_double_bounce_on_receiver_side():
    assert rally_winner(ev(("hit", "right"), ("bounce", "left"), ("bounce", "left"))) == "right"


def test_serve_own_side_then_opponent_side_is_legal():  # Review Focus 3
    assert rally_winner(ev(("serve", "right"), ("bounce", "right"), ("bounce", "left"))) == "right"


def test_serve_landing_straight_on_opponent_side_is_a_fault():
    events = ev(("serve", "right"), ("bounce", "left"))
    assert rally_winner(events) == "left"
    assert _infer_hits(events + [Event(40, "bounce", "right")])[2] == Event(30, "hit", "left", "inferred")


def test_net_crossing_between_serve_bounces_keeps_the_rally_live():
    events = ev(("serve", "left"), ("bounce", "left"), ("net", None), ("bounce", "right"))
    assert _infer_hits(events) == events
    assert rally_winner(events) == "left"
    assert rally_winner(events + [Event(50, "hit", "right"), Event(60, "bounce", "left")]) == "right"


def test_serve_with_only_own_side_bounce_is_a_fault():
    assert rally_winner(ev(("serve", "left"), ("bounce", "left"))) == "right"


def test_net_event_then_legal_bounce_continues():  # Review Focus 4
    assert rally_winner(ev(("hit", "left"), ("net", "left"), ("bounce", "right"))) == "left"


def test_earlier_shots_do_not_matter_only_last_hit():
    events = ev(("serve", "right"), ("bounce", "right"), ("bounce", "left"),
                ("hit", "left"), ("bounce", "right"), ("hit", "right"), ("bounce", "right"))
    assert rally_winner(events) == "left"


def test_unknown_bounce_side_is_unjudgeable():
    assert rally_winner(ev(("hit", "right"), ("bounce", None))) is None


def test_unknown_second_serve_bounce_is_unjudgeable():
    assert rally_winner(ev(("serve", "right"), ("bounce", "right"), ("bounce", None))) is None


def test_no_hit_is_unjudgeable():
    assert rally_winner(ev(("bounce", "left"), ("net", "right"))) is None
    assert rally_winner([]) is None


def test_game_2_76289_right_bounce_then_76375_left_bounce_implies_right_hit():
    # left block 76230, bounce right 76289, net 76363, bounce left 76375; right's return is not labelled
    events = [Event(76230, "hit", "left"), Event(76289, "bounce", "right"),
              Event(76363, "net", "right"), Event(76375, "bounce", "left")]
    assert rally_winner(events) == "right"


def test_net_then_opposite_side_bounces_imply_hit_by_first_bounce_side():  # synthetic frames
    events = [Event(100, "hit", "left"), Event(130, "net", "right"),
              Event(150, "bounce", "right"), Event(210, "bounce", "left")]
    assert rally_winner(events) == "right"


def test_serve_own_side_then_opposite_bounce_infers_no_hit():
    events = ev(("serve", "right"), ("bounce", "right"), ("bounce", "left"))
    assert not [e for e in _infer_hits(events) if e.detail == "inferred"]
    assert rally_winner(events) == "right"


def test_bounces_after_the_serve_pair_still_infer_a_hit():
    events = ev(("serve", "right"), ("bounce", "right"), ("bounce", "left"), ("bounce", "right"))
    assert [(e.kind, e.side) for e in _infer_hits(events) if e.detail == "inferred"] == [("hit", "left")]


def test_unknown_side_in_a_bounce_pair_infers_nothing():
    events = [Event(10, "hit", "left"), Event(20, "bounce", "right"), Event(30, "bounce", None)]
    assert rally_winner(events) == "left"


# ITTF Statutes 2026, Laws 2.9.1.1 (a service that touches the net assembly, and is otherwise correct, is a let),
# 2.5.4 (a let is a rally whose result is not scored) and 2.10.1.1 (unless the rally is a let, the receiver
# scores when the server fails to make a correct service).
def test_let_serve_scores_no_point():
    touch = Event(25, "net", None, "touch")
    events = ev(("serve", "right"), ("bounce", "right"), ("bounce", "left"))
    assert rally_winner(events + [touch]) is None
    returned = events + [touch, Event(40, "hit", "left"), Event(50, "bounce", "left")]
    assert rally_winner(returned) is None  # still a let when the receiver plays it


def test_serve_that_touches_the_net_and_falls_short_is_a_fault():
    events = ev(("serve", "right"), ("bounce", "right")) + [Event(25, "net", None, "touch")]
    assert rally_winner(events) == "left"


def test_net_touch_after_the_serve_keeps_the_rally_live():
    events = ev(("serve", "right"), ("bounce", "right"), ("bounce", "left"), ("hit", "left"), ("bounce", "right"))
    assert rally_winner(events + [Event(45, "net", None, "touch")]) == "left"


def test_let_serve_that_touches_the_net_twice_scores_no_point():
    events = ev(("serve", "right"), ("bounce", "right"), ("bounce", "left"))
    touches = [Event(23, "net", None, "touch"), Event(27, "net", None, "touch")]  # rolled on the net cord
    assert rally_winner(events + touches) is None
