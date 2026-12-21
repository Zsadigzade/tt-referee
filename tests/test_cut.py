from tt_referee import cut, judge
from tt_referee.labels import Event

FAR = (0, 0, 1920, 1080)


def ev(*items):
    """'b' / 'h' + 'l' / 'r' and a frame, e.g. ("bl", 100)."""
    return [Event(f, {"b": "bounce", "h": "hit"}[k[0]], {"l": "left", "r": "right"}[k[1]]) for k, f in items]


def winners(events):
    return [judge.rally_winner(r) for r in cut.rallies(events)]


def test_serve_starts_a_rally_and_silence_ends_it():
    first, second = cut.rallies(ev(("bl", 100), ("br", 145), ("hr", 170), ("bl", 215),
                                   ("br", 900), ("bl", 945), ("hl", 965)))
    assert [(e.kind, e.side) for e in first] == [
        ("serve", "left"), ("bounce", "left"), ("bounce", "right"), ("hit", "right"), ("bounce", "left")]
    assert first[0].frame == 86 and first[-1].frame == 215
    assert judge.rally_winner(first) == "right"  # the left player never returns it
    assert second[0].side == "right" and judge.rally_winner(second) == "right"  # left's return never lands


def test_touches_after_the_point_do_not_count():
    serve = ("bl", 100), ("br", 145)
    # out: right catches left's ball that never bounced on the right side
    assert winners(ev(*serve, ("hr", 170), ("bl", 215), ("hl", 240), ("hr", 290), ("bl", 330))) == ["right"]
    # double bounce on the right side, then somebody plays on
    assert winners(ev(*serve, ("br", 195), ("hr", 210), ("bl", 250))) == ["left"]
    # into the net: the ball comes down on the hitter's own side
    assert winners(ev(*serve, ("hr", 170), ("br", 200), ("hl", 260))) == ["left"]


def test_passing_the_ball_back_is_not_a_serve():
    assert cut.rallies(ev(("bl", 100), ("br", 156))) == []  # slow and nobody replies
    assert len(cut.rallies(ev(("bl", 100), ("br", 156), ("hr", 180)))) == 1
    assert cut.rallies(ev(("bl", 100), ("br", 170), ("hr", 190))) == []  # too slow for any serve


def test_times_are_in_seconds():
    half = cut.rallies(ev(("bl", 50), ("br", 72), ("hr", 85), ("bl", 108)), fps=60)
    assert [e.frame for e in half[0]] == [43, 50, 72, 85, 108]


def test_floor_bounces_are_dropped():
    events = ev(("bl", 10), ("br", 60), ("hr", 80), ("bl", 100))
    track = {10: (500, 500, 1), 58: (1200, 500, 1), 80: (1700, 900, 1), 100: (300, 900, 1)}
    kept = cut.on_table(events, track, (400, 400, 1500, 600))
    assert [e.frame for e in kept] == [10, 60, 80]  # 60 is judged by the nearest detection; hits always stay
    assert cut.on_table(events, track, FAR) == events


def test_let_serve_is_cut_and_scores_no_point():
    events = ev(("bl", 100), ("br", 145))
    events.insert(1, Event(120, "net", "left", "touch"))
    (rally,) = cut.rallies(events)
    assert judge.rally_winner(rally) is None


def test_serve_into_the_net_gives_the_receiver_the_point():
    """ITTF Law 2.10.1.1: a serve that is not correct gives the receiver the point."""
    events = ev(("hl", 85), ("bl", 100), ("hl", 400))
    events.insert(2, Event(118, "net", "left", "touch"))
    (rally,) = cut.rallies(events)
    assert [(e.kind, e.side) for e in rally] == [("serve", "left"), ("bounce", "left"), ("net", "left")]
    assert judge.rally_winner(rally) == "right"
    assert cut.rallies([e for e in events if e.frame != 85]) == []  # no racket before the bounce: not a serve
    assert cut.rallies([e for e in events if e.frame != 118]) == []  # the ball just stops: no clear evidence
