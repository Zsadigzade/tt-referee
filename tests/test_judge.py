from tt_referee.judge import rally_winner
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
    assert rally_winner(ev(("serve", "right"), ("bounce", "left"))) == "left"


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
